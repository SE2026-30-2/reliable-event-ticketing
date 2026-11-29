package com.ticketing.catalog.infrastructure.scheduling;

import com.ticketing.catalog.application.port.CancelReservationCommand;
import com.ticketing.catalog.application.port.CancelReservationUseCase;
import com.ticketing.catalog.application.port.ConfirmReservationCommand;
import com.ticketing.catalog.application.port.ConfirmReservationUseCase;
import com.ticketing.catalog.application.port.RefundReservationUseCase;
import com.ticketing.catalog.application.port.ReservationPaymentGuardPort;
import com.ticketing.catalog.application.port.ReservationPaymentGuardPort.ReservationCandidate;
import com.ticketing.catalog.application.port.TicketRepositoryPort;
import com.ticketing.catalog.domain.model.Ticket;
import com.ticketing.shared.application.IdBatchCursor;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.time.Instant;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import java.util.stream.Collectors;

/**
 * Sweeps RESERVED tickets whose reservation window lapsed with no payment outcome ever arriving
 * (an abandoned checkout) and cancels them, releasing their held quota - the exact same {@link
 * CancelReservationUseCase} a payment-failed event triggers, just fired by a clock instead of a
 * message, with a reason string that says so.
 */
@Component
@RequiredArgsConstructor
@Slf4j
public class ExpireReservationsJob {

    private static final int RECOVERY_BATCH_SIZE = 32;
    private final TicketRepositoryPort ticketRepositoryPort;
    private final CancelReservationUseCase cancelReservationUseCase;
    private final ReservationPaymentGuardPort payments;
    private final ConfirmReservationUseCase confirmReservation;
    private final RefundReservationUseCase refundReservation;
    private final IdBatchCursor issuanceCursor = new IdBatchCursor(RECOVERY_BATCH_SIZE);
    private final IdBatchCursor revocationCursor = new IdBatchCursor(RECOVERY_BATCH_SIZE);

    @Scheduled(fixedDelay = 60_000)
    public void expireStaleReservations() {
        List<Ticket> expired = ticketRepositoryPort.findExpiredReservations(Instant.now());
        if (expired.isEmpty()) {
            return;
        }
        Set<UUID> reservationIds = expired.stream().map(Ticket::getReservationId).collect(Collectors.toSet());
        for (UUID reservationId : reservationIds) {
            cancelReservationUseCase.cancelReservation(new CancelReservationCommand(reservationId, "reservation expired"));
        }
        log.info("Checked {} expired reservation(s) ({} ticket(s))", reservationIds.size(), expired.size());
    }

    @Scheduled(fixedDelay = 60_000, initialDelay = 60_000, scheduler = "catalogRecoveryScheduler")
    public synchronized void reconcileTicketState() {
        // Allow the normal Kafka listener to handle fresh completions. These calls take the same
        // reservation lock and are safe even if Kafka delivers an event at the same time.
        Instant completedBefore = Instant.now().minusSeconds(60);
        var paid = issuanceCursor.next(payments::latestPaymentId,
                (after, through, limit) -> payments.findPaidReservationsAwaitingIssuance(completedBefore, after, through, limit),
                ReservationCandidate::paymentId);
        for (var candidate : paid) {
            UUID reservationId = candidate.reservationId();
            try {
                confirmReservation.confirmReservation(new ConfirmReservationCommand(reservationId));
            } catch (RuntimeException e) {
                log.warn("Could not issue paid reservation {}", reservationId, e);
            }
        }
        var refunded = revocationCursor.next(payments::latestPaymentId, payments::findRefundedReservationsAwaitingRevocation,
                ReservationCandidate::paymentId);
        for (var candidate : refunded) {
            UUID reservationId = candidate.reservationId();
            try {
                refundReservation.refundReservation(reservationId);
            } catch (RuntimeException e) {
                log.warn("Could not revoke refunded reservation {}", reservationId, e);
            }
        }
    }
}

package com.ticketing.catalog.infrastructure.scheduling;

import com.ticketing.catalog.application.port.ConfirmReservationCommand;
import com.ticketing.catalog.application.port.ConfirmReservationUseCase;
import com.ticketing.catalog.infrastructure.persistence.SpringDataTicketJpaRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.PageRequest;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.time.Instant;
import java.util.UUID;

/** Recovers paid reservations when the normal Kafka path has not issued their tickets. */
@Component
@RequiredArgsConstructor
@Slf4j
public class RecoverPaidReservationsJob {
    private static final Duration ISSUANCE_GRACE = Duration.ofMinutes(2);
    private static final PageRequest RECOVERY_BATCH = PageRequest.of(0, 100);

    private final SpringDataTicketJpaRepository tickets;
    private final ConfirmReservationUseCase confirmReservation;

    @Scheduled(fixedDelay = 60_000, initialDelay = 60_000)
    public void recoverPaidReservations() {
        Instant completedBefore = Instant.now().minus(ISSUANCE_GRACE);
        for (UUID reservationId : tickets.findPaidReservationsAwaitingIssuance(completedBefore, RECOVERY_BATCH)) {
            try {
                // The use case rechecks payment and ticket status under the reservation lock.
                confirmReservation.confirmReservation(new ConfirmReservationCommand(reservationId));
            } catch (RuntimeException ex) {
                log.error("Failed to recover issuance for reservation {}; will retry on a later run", reservationId, ex);
            }
        }
    }
}

package com.ticketing.payment.infrastructure.catalog;

import com.ticketing.catalog.application.port.ReservationPaymentGuardPort;
import com.ticketing.payment.application.port.PaymentRequestRepositoryPort;
import com.ticketing.payment.domain.model.PaymentRequest;
import com.ticketing.payment.domain.model.PaymentStatus;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

@Component
@RequiredArgsConstructor
public class ReservationPaymentGuardAdapter implements ReservationPaymentGuardPort {

    private final PaymentRequestRepositoryPort paymentRequestRepositoryPort;

    @Override
    public boolean protectsFromCancellation(UUID reservationId) {
        return paymentRequestRepositoryPort.findStatusByReservationId(reservationId)
                .filter(status -> status == PaymentStatus.PENDING || status == PaymentStatus.COMPLETED)
                .isPresent();
    }

    @Override
    public boolean allowsIssuing(UUID reservationId) {
        return paymentRequestRepositoryPort.findStatusByReservationId(reservationId)
                .filter(PaymentStatus.COMPLETED::equals)
                .isPresent();
    }

    @Override
    public boolean markCapturedForRefund(UUID reservationId, String reason) {
        return paymentRequestRepositoryPort.markRefundRequiredIfCaptured(reservationId, reason);
    }

    @Override
    public long latestPaymentId() {
        return paymentRequestRepositoryPort.latestPaymentId();
    }

    @Override
    public List<ReservationCandidate> findPaidReservationsAwaitingIssuance(Instant completedBefore, long afterId,
            long throughId, int limit) {
        return paymentRequestRepositoryPort.findPaidReservationsAwaitingIssuance(completedBefore, afterId, throughId, limit).stream()
                .map(ReservationPaymentGuardAdapter::candidate).toList();
    }

    @Override
    public List<ReservationCandidate> findRefundedReservationsAwaitingRevocation(long afterId, long throughId, int limit) {
        return paymentRequestRepositoryPort.findRefundedReservationsAwaitingRevocation(afterId, throughId, limit).stream()
                .map(ReservationPaymentGuardAdapter::candidate).toList();
    }

    private static ReservationCandidate candidate(PaymentRequest payment) {
        return new ReservationCandidate(payment.getId(), payment.getReservationId());
    }
}

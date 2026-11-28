package com.ticketing.payment.infrastructure.catalog;

import com.ticketing.catalog.application.port.ReservationPaymentGuardPort;
import com.ticketing.payment.application.port.PaymentRequestRepositoryPort;
import com.ticketing.payment.domain.model.PaymentStatus;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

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
}

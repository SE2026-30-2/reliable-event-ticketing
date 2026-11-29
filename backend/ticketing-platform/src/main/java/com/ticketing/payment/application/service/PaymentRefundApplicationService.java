package com.ticketing.payment.application.service;

import com.ticketing.catalog.application.port.RefundReservationUseCase;
import com.ticketing.payment.application.port.OnlinePaymentPort;
import com.ticketing.payment.application.port.OnlinePaymentPort.RefundResult;
import com.ticketing.payment.application.port.PaymentRequestRepositoryPort;
import com.ticketing.payment.application.port.ReservationPricingPort;
import com.ticketing.payment.domain.event.PaymentRefundedEvent;
import com.ticketing.payment.domain.exception.PaymentNotFoundException;
import com.ticketing.payment.domain.exception.PaymentNotRefundableException;
import com.ticketing.payment.domain.model.PaymentRequest;
import com.ticketing.payment.domain.model.PaymentStatus;
import com.ticketing.shared.application.port.OutboxEventPublisherPort;
import com.ticketing.shared.application.IdBatchCursor;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionOperations;

import java.time.Instant;
import java.util.UUID;

@Service
@RequiredArgsConstructor
@Slf4j
@ConditionalOnProperty(name = "ticketing.payment.provider", havingValue = "vnpay")
@Transactional(propagation = Propagation.NOT_SUPPORTED)
public class PaymentRefundApplicationService {

    private static final int MAX_REFUND_LOOKUPS = 12;
    private static final int MAX_REFUND_SUBMISSIONS = 2;
    private static final long REFUND_SUBMISSION_GRACE_SECONDS = 20;

    private final PaymentRequestRepositoryPort repository;
    private final OnlinePaymentPort provider;
    private final ReservationPricingPort reservations;
    private final RefundReservationUseCase catalog;
    private final OutboxEventPublisherPort outbox;
    private final TransactionOperations transactions;
    private final IdBatchCursor lookupCursor = new IdBatchCursor(MAX_REFUND_LOOKUPS);
    private final IdBatchCursor submissionCursor = new IdBatchCursor(MAX_REFUND_SUBMISSIONS);

    public PaymentRequest refund(UUID paymentRequestId, String requestedBy) {
        PaymentRequest payment = find(paymentRequestId);
        RefundWork work = transactions.execute(status -> claim(payment, PaymentStatus.COMPLETED, true));
        if (work == null) {
            throw new PaymentNotRefundableException("Only a COMPLETED VNPAY payment can be refunded");
        }
        PaymentRequest current = work.submit()
                || work.payment().getRefundRequestedAt().isBefore(Instant.now().minusSeconds(REFUND_SUBMISSION_GRACE_SECONDS))
                ? process(work, requestedBy) : work.payment();
        if (current.getStatus() == PaymentStatus.REFUNDED) {
            return current;
        }
        throw new PaymentNotRefundableException(current.isRefundRejected()
                ? "VNPay refused the refund" : "VNPay refund is awaiting confirmation");
    }

    public synchronized void reconcile() {
        Instant startedBefore = Instant.now().minusSeconds(REFUND_SUBMISSION_GRACE_SECONDS);
        var lookups = lookupCursor.next(repository::latestPaymentId,
                (after, through, limit) -> repository.findUnconfirmedRefunds(startedBefore, after, through, limit),
                PaymentRequest::getId);
        for (PaymentRequest payment : lookups) {
            reconcile(new RefundWork(payment, false));
        }
        var submissions = submissionCursor.next(repository::latestPaymentId, repository::findPaymentsAwaitingRefund,
                PaymentRequest::getId);
        for (PaymentRequest payment : submissions) {
            try {
                RefundWork work = transactions.execute(status -> claim(payment, PaymentStatus.REFUND_REQUIRED, false));
                if (work != null && work.submit()) {
                    reconcile(work);
                }
            } catch (RuntimeException e) {
                log.warn("Could not prepare refund for payment {}", payment.getPaymentRequestId(), e);
            }
        }
    }

    private void reconcile(RefundWork work) {
        try {
            process(work, "system");
        } catch (RuntimeException e) {
            log.warn("Could not reconcile refund for payment {}", work.payment().getPaymentRequestId(), e);
        }
    }

    private RefundWork claim(PaymentRequest payment, PaymentStatus eligible, boolean retryRejected) {
        reservations.lockReservation(payment.getReservationId());
        PaymentRequest current = findForUpdate(payment.getPaymentRequestId());
        if (!"VNPAY".equals(current.getProvider()) || current.getStatus() != eligible) {
            return null;
        }
        if (current.getRefundRequestId() != null && !(retryRejected && current.isRefundRejected())) {
            return new RefundWork(current, false);
        }
        // Commit this before making the remote call. After an ambiguous result, only query the
        // provider; a process restart must never silently submit a second refund.
        current.setRefundRequestId(UUID.randomUUID());
        current.setRefundRequestedAt(Instant.now());
        current.setRefundRejected(false);
        return new RefundWork(repository.save(current), true);
    }

    private PaymentRequest process(RefundWork work, String requestedBy) {
        PaymentRequest payment = work.payment();
        RefundResult result;
        try {
            result = work.submit() ? provider.refund(payment, requestedBy) : provider.lookupRefund(payment);
        } catch (RuntimeException e) {
            log.warn("Refund {} is awaiting provider confirmation for payment {}: {}",
                    payment.getRefundRequestId(), payment.getPaymentRequestId(), e.getMessage());
            return find(payment.getPaymentRequestId());
        }
        if (result.accepted() || result.rejected()) {
            return transactions.execute(status -> applyOutcome(payment, result));
        }
        return find(payment.getPaymentRequestId());
    }

    private PaymentRequest applyOutcome(PaymentRequest attempt, RefundResult result) {
        reservations.lockReservation(attempt.getReservationId());
        PaymentRequest payment = findForUpdate(attempt.getPaymentRequestId());
        if (!attempt.getRefundRequestId().equals(payment.getRefundRequestId())
                || payment.getStatus() == PaymentStatus.REFUNDED) {
            return payment;
        }
        if (result.rejected()) {
            payment.setRefundRejected(true);
            log.warn("VNPay refused refund {} for payment {}: {}",
                    payment.getRefundRequestId(), payment.getPaymentRequestId(), result.message());
            return repository.save(payment);
        }

        boolean adminRefund = payment.getStatus() == PaymentStatus.COMPLETED;
        payment.setStatus(PaymentStatus.REFUNDED);
        payment.setRefundedAt(Instant.now());
        payment.setRefundRejected(false);
        PaymentRequest saved = repository.save(payment);
        catalog.refundReservation(saved.getReservationId());
        if (adminRefund) {
            outbox.publish(saved.getPaymentRequestId().toString(), "payment-refunded", "payment-refunded",
                    new PaymentRefundedEvent(UUID.randomUUID(), saved.getPaymentRequestId(), saved.getReservationId()));
        }
        log.info("Refund {} confirmed for payment {}", saved.getRefundRequestId(), saved.getPaymentRequestId());
        return saved;
    }

    private PaymentRequest find(UUID paymentRequestId) {
        return repository.findByPaymentRequestId(paymentRequestId)
                .orElseThrow(() -> new PaymentNotFoundException(paymentRequestId.toString()));
    }

    private PaymentRequest findForUpdate(UUID paymentRequestId) {
        return repository.findByPaymentRequestIdForUpdate(paymentRequestId)
                .orElseThrow(() -> new PaymentNotFoundException(paymentRequestId.toString()));
    }

    private record RefundWork(PaymentRequest payment, boolean submit) {
    }
}

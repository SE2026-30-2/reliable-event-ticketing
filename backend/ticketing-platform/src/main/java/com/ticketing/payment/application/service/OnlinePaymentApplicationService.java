package com.ticketing.payment.application.service;

import com.ticketing.payment.application.port.OnlinePaymentPort;
import com.ticketing.payment.application.port.OnlinePaymentPort.ProviderTransaction;
import com.ticketing.payment.application.port.OnlinePaymentPort.TransactionState;
import com.ticketing.payment.application.port.OnlinePaymentUseCase;
import com.ticketing.payment.application.port.PaymentRequestRepositoryPort;
import com.ticketing.payment.application.port.ReservationPricingPort;
import com.ticketing.payment.domain.event.PaymentCompletedEvent;
import com.ticketing.payment.domain.event.PaymentFailedEvent;
import com.ticketing.payment.domain.exception.PaymentNotFoundException;
import com.ticketing.payment.domain.model.PaymentRequest;
import com.ticketing.payment.domain.model.PaymentStatus;
import com.ticketing.shared.application.port.OutboxEventPublisherPort;
import com.ticketing.shared.application.IdBatchCursor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionOperations;

import java.time.Duration;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Settles online payments. Three things can tell us the outcome - the provider's IPN, the buyer's
 * return trip (which asks the provider), and the reconciliation job (same question, on a timer) -
 * and all funnel into {@link #settle}. The first verdict closes a pending payment. A confirmed
 * charge after a failed verdict is recorded for refund without reopening the reservation.
 *
 * <p>Never trusts the browser: the return URL's query string is not used for state at all - only
 * a signed IPN or a signed query response from the provider is.
 */
@Service
@ConditionalOnProperty(name = "ticketing.payment.provider", havingValue = "vnpay")
@Slf4j
@Transactional
public class OnlinePaymentApplicationService implements OnlinePaymentUseCase {

    private static final int MAX_LOOKUPS_PER_BATCH = 20;
    private static final String EXPIRED_WITHOUT_PAYMENT = "payment window expired";
    private static final Duration LATE_SETTLEMENT_WINDOW = Duration.ofMinutes(30);

    private final PaymentRequestRepositoryPort repository;
    private final OnlinePaymentPort provider;
    private final OutboxEventPublisherPort outbox;
    private final ReservationPricingPort reservations;
    private final TransactionOperations transactions;
    private final PaymentRefundApplicationService refunds;
    private final Duration queryAfter;
    private final Duration expiryGrace;
    private final IdBatchCursor pendingCursor = new IdBatchCursor(MAX_LOOKUPS_PER_BATCH);
    private final IdBatchCursor lateCursor = new IdBatchCursor(MAX_LOOKUPS_PER_BATCH);

    public OnlinePaymentApplicationService(PaymentRequestRepositoryPort repository, OnlinePaymentPort provider,
                                           OutboxEventPublisherPort outbox, ReservationPricingPort reservations,
                                           TransactionOperations transactions, PaymentRefundApplicationService refunds,
                                           @Value("${ticketing.payment.reconcile.query-after-seconds:90}") long queryAfterSeconds,
                                           @Value("${ticketing.payment.reconcile.expiry-grace-seconds:120}") long expiryGraceSeconds) {
        this.repository = repository;
        this.provider = provider;
        this.outbox = outbox;
        this.reservations = reservations;
        this.transactions = transactions;
        this.refunds = refunds;
        this.queryAfter = Duration.ofSeconds(queryAfterSeconds);
        this.expiryGrace = Duration.ofSeconds(expiryGraceSeconds);
    }

    // ---- IPN ----------------------------------------------------------------------------

    @Override
    public Map<String, String> handleIpn(Map<String, String> params) {
        var callback = provider.verifyCallback(params);
        if (callback.isEmpty()) {
            log.warn("IPN rejected: bad signature or malformed");
            return rsp("97", "Invalid signature");
        }
        var cb = callback.get();
        var payment = repository.findByTxnRef(cb.txnRef());
        if (payment.isEmpty()) {
            return rsp("01", "Order not found");
        }
        PaymentRequest p = payment.get();
        if (p.getAmountCents() != cb.amountCents()) {
            log.error("IPN amount mismatch for {}: expected {} got {}", cb.txnRef(), p.getAmountCents(), cb.amountCents());
            return rsp("04", "Invalid amount");
        }
        if (p.getStatus() != PaymentStatus.PENDING && !(cb.success() && p.getStatus() == PaymentStatus.FAILED)) {
            return rsp("02", "Order already confirmed"); // duplicate delivery - already settled
        }
        boolean changed = settle(p, cb.success(), cb.providerTxnNo(), cb.payDate(),
                cb.success() ? null : "provider code " + cb.responseCode());
        return changed ? rsp("00", "Confirm Success") : rsp("02", "Order already confirmed");
    }

    // ---- buyer return trip --------------------------------------------------------------

    @Override
    @Transactional(propagation = Propagation.NOT_SUPPORTED)
    public PaymentRequest sync(String txnRef, String requesterEmail) {
        PaymentRequest p = transactions.execute(status -> {
            PaymentRequest payment = repository.findByTxnRef(txnRef).orElseThrow(() -> new PaymentNotFoundException(txnRef));
            reservations.assertOwnedBy(payment.getReservationId(), requesterEmail);
            return payment;
        });
        ProviderTransaction answer = null;
        if (p.getStatus() == PaymentStatus.PENDING || canCheckExpiredPayment(p, Instant.now())) {
            try {
                answer = provider.query(p);
            } catch (RuntimeException e) {
                // Provider unreachable: report the still-pending state; the buyer polls, IPN/job settle it.
                log.warn("Sync of {} could not reach the provider: {}", txnRef, e.getMessage());
            }
        }
        ProviderTransaction result = answer;
        return transactions.execute(status -> {
            if (result != null) {
                resolveByQuery(p, false, result);
            }
            return repository.findByTxnRef(txnRef).orElse(p);
        });
    }

    @Override
    @Transactional(readOnly = true)
    public PaymentRequest getByReservation(UUID reservationId, String requesterEmail) {
        reservations.assertOwnedBy(reservationId, requesterEmail);
        return repository.findByReservationId(reservationId).orElseThrow(() -> new PaymentNotFoundException(reservationId.toString()));
    }

    // ---- admin refund -------------------------------------------------------------------

    @Override
    @Transactional(propagation = Propagation.NOT_SUPPORTED)
    public PaymentRequest refund(UUID paymentRequestId, String requestedBy) {
        return refunds.refund(paymentRequestId, requestedBy);
    }

    // ---- reconciliation -----------------------------------------------------------------

    @Override
    @Transactional(propagation = Propagation.NOT_SUPPORTED)
    public synchronized void reconcile() {
        Instant now = Instant.now();
        Instant expiredBefore = now.minus(expiryGrace);
        var missedPayments = lateCursor.next(repository::latestPaymentId,
                (after, through, limit) -> repository.findRecentFailedPayments(
                        EXPIRED_WITHOUT_PAYMENT, now.minus(LATE_SETTLEMENT_WINDOW), after, through, limit),
                PaymentRequest::getId);
        var pendingPayments = pendingCursor.next(repository::latestPaymentId,
                (after, through, limit) -> repository.findPendingPayments(now.minus(queryAfter), expiredBefore, after, through, limit),
                PaymentRequest::getId);
        for (PaymentRequest p : pendingPayments) {
            boolean pastDeadline = p.getPayExpiresAt() != null && !p.getPayExpiresAt().isAfter(expiredBefore);
            reconcilePayment(p, pastDeadline);
        }
        for (PaymentRequest p : missedPayments) {
            reconcilePayment(p, false);
        }
        refunds.reconcile();
    }

    private void reconcilePayment(PaymentRequest payment, boolean pastDeadline) {
        try {
            ProviderTransaction tx = provider.query(payment);
            transactions.executeWithoutResult(status -> resolveByQuery(payment, pastDeadline, tx));
        } catch (RuntimeException e) {
            log.warn("Reconciliation of payment {} failed; will retry", payment.getTxnRef(), e);
        }
    }

    private boolean canCheckExpiredPayment(PaymentRequest payment, Instant now) {
        return payment.getStatus() == PaymentStatus.FAILED
                && EXPIRED_WITHOUT_PAYMENT.equals(payment.getFailureReason())
                && payment.getCompletedAt() != null
                && !payment.getCompletedAt().isBefore(now.minus(LATE_SETTLEMENT_WINDOW));
    }

    // ---- internals ----------------------------------------------------------------------

     /** Asks the provider. With {@code pastDeadline}, "no record" / "still pending" means the buyer
     * never finished - fail it so the reservation is freed instead of being held forever. */
    private void resolveByQuery(PaymentRequest p, boolean pastDeadline, ProviderTransaction tx) {
        if (tx.state() == TransactionState.SUCCESS) {
            if (tx.amountCents() != p.getAmountCents()) {
                log.error("Query amount mismatch for {}: expected {} got {}", p.getTxnRef(), p.getAmountCents(), tx.amountCents());
                return;
            }
            settle(p, true, tx.providerTxnNo(), tx.payDate(), null);
        } else if (p.getStatus() != PaymentStatus.PENDING) {
            return; // A late lookup is only used to identify a confirmed charge.
        } else if (tx.state() == TransactionState.FAILED) {
            settle(p, false, tx.providerTxnNo(), tx.payDate(), "provider: " + tx.message());
        } else if (pastDeadline) {
            settle(p, false, null, null, EXPIRED_WITHOUT_PAYMENT);
        }
    }

    private boolean settle(PaymentRequest p, boolean success, String providerTxnNo, String payDate, String failureReason) {
        reservations.lockReservation(p.getReservationId());
        PaymentRequest transition = copyOf(p);
        transition.setCompletedAt(Instant.now());
        transition.setProviderTxnNo(providerTxnNo);
        transition.setProviderPaidAt(payDate);
        if (p.getStatus() == PaymentStatus.FAILED) {
            return success && recordLateCharge(p, transition);
        }

        if (success && reservations.isStillHeld(p.getReservationId())) {
            transition.setStatus(PaymentStatus.COMPLETED);
        } else if (success) {
            // Paid, but the reservation is gone (cancelled meanwhile): never keep money for nothing.
            transition.setStatus(PaymentStatus.REFUND_REQUIRED);
            transition.setFailureReason("paid but reservation no longer held");
        } else {
            transition.setStatus(PaymentStatus.FAILED);
            transition.setFailureReason(failureReason);
        }

        // A conditional database update is the arbiter when IPN, sync, and reconciliation race.
        // Publish only after this call wins; the surrounding transaction keeps the update and
        // outbox record atomic. Persistence/outbox exceptions intentionally propagate to the caller.
        if (!repository.saveIfPending(transition)) {
            return success && recordLateCharge(p, transition);
        }
        copySettlementFields(transition, p);
        if (p.getStatus() == PaymentStatus.COMPLETED) {
            outbox.publish(p.getPaymentRequestId().toString(), "payment-completed", "payment-completed",
                    new PaymentCompletedEvent(UUID.randomUUID(), p.getPaymentRequestId(), p.getReservationId()));
        } else if (success) {
            log.error("Payment {} succeeded but reservation {} is not held - refund required", p.getTxnRef(), p.getReservationId());
        } else {
            outbox.publish(p.getPaymentRequestId().toString(), "payment-failed", "payment-failed",
                    new PaymentFailedEvent(UUID.randomUUID(), p.getPaymentRequestId(), p.getReservationId(),
                            failureReason == null ? "declined" : failureReason));
        }
        log.info("Payment {} settled -> {}", p.getTxnRef(), p.getStatus());
        return true;
    }

    private boolean recordLateCharge(PaymentRequest payment, PaymentRequest transition) {
        transition.setStatus(PaymentStatus.REFUND_REQUIRED);
        // The failure may already have released the reservation. Never reopen a failed checkout.
        transition.setFailureReason("payment confirmed after checkout was closed");
        if (!repository.saveIfFailed(transition)) {
            return false;
        }
        copySettlementFields(transition, payment);
        log.warn("Late charge for payment {} requires a refund", payment.getTxnRef());
        return true;
    }

    private static PaymentRequest copyOf(PaymentRequest p) {
        return PaymentRequest.builder()
                .id(p.getId())
                .paymentRequestId(p.getPaymentRequestId())
                .reservationId(p.getReservationId())
                .amountCents(p.getAmountCents())
                .status(p.getStatus())
                .createdAt(p.getCreatedAt())
                .completedAt(p.getCompletedAt())
                .provider(p.getProvider())
                .txnRef(p.getTxnRef())
                .providerTxnNo(p.getProviderTxnNo())
                .providerCreatedAt(p.getProviderCreatedAt())
                .providerPaidAt(p.getProviderPaidAt())
                .payExpiresAt(p.getPayExpiresAt())
                .failureReason(p.getFailureReason())
                .refundedAt(p.getRefundedAt())
                .paymentUrl(p.getPaymentUrl())
                .build();
    }

    private static void copySettlementFields(PaymentRequest source, PaymentRequest target) {
        target.setStatus(source.getStatus());
        target.setCompletedAt(source.getCompletedAt());
        target.setProviderTxnNo(source.getProviderTxnNo());
        target.setProviderPaidAt(source.getProviderPaidAt());
        target.setFailureReason(source.getFailureReason());
    }

    private static Map<String, String> rsp(String code, String message) {
        Map<String, String> m = new LinkedHashMap<>();
        m.put("RspCode", code);
        m.put("Message", message);
        return m;
    }
}

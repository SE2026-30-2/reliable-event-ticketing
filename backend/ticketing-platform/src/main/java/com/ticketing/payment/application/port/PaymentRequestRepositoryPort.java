package com.ticketing.payment.application.port;

import com.ticketing.payment.domain.model.PaymentRequest;
import com.ticketing.payment.domain.model.PaymentStatus;

import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

public interface PaymentRequestRepositoryPort {
    PaymentRequest save(PaymentRequest paymentRequest);

    /**
     * Persist a settlement only while the stored payment is still PENDING.
     *
     * @return true if this call changed the pending row, false if another transition already won
     */
    boolean saveIfPending(PaymentRequest paymentRequest);

    /** Records a confirmed late charge on a payment previously closed as failed. */
    boolean saveIfFailed(PaymentRequest paymentRequest);

    Optional<PaymentRequest> findByReservationId(UUID reservationId);

    /** COMPLETED -> REFUND_REQUIRED for a real (non-FREE, amount > 0) capture; false when nothing matched. */
    boolean markRefundRequiredIfCaptured(UUID reservationId, String reason);

    Optional<PaymentRequest> findByTxnRef(String txnRef);

    Optional<PaymentRequest> findByPaymentRequestId(UUID paymentRequestId);

    Optional<PaymentRequest> findByPaymentRequestIdForUpdate(UUID paymentRequestId);

    long latestPaymentId();

    List<PaymentRequest> findPendingPayments(Instant createdBefore, Instant expiresBefore, long afterId, long throughId, int limit);

    List<PaymentRequest> findRecentFailedPayments(String failureReason, Instant since, long afterId, long throughId, int limit);

    List<PaymentRequest> findUnconfirmedRefunds(Instant startedBefore, long afterId, long throughId, int limit);

    List<PaymentRequest> findPaymentsAwaitingRefund(long afterId, long throughId, int limit);

    List<PaymentRequest> findPaidReservationsAwaitingIssuance(Instant completedBefore, long afterId, long throughId, int limit);

    List<PaymentRequest> findRefundedReservationsAwaitingRevocation(long afterId, long throughId, int limit);

    Optional<PaymentStatus> findStatusByReservationId(UUID reservationId);
}

package com.ticketing.payment.infrastructure.persistence;

import jakarta.persistence.LockModeType;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;

import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;
import java.util.UUID;
import java.time.Instant;

public interface SpringDataPaymentRequestJpaRepository extends JpaRepository<PaymentRequestEntity, Long> {
    Optional<PaymentRequestEntity> findByReservationId(UUID reservationId);

    Optional<PaymentRequestEntity> findByTxnRef(String txnRef);

    @Modifying(clearAutomatically = true, flushAutomatically = true)
    @Query("UPDATE PaymentRequestEntity p SET p.status = :status, p.completedAt = :completedAt, "
            + "p.providerTxnNo = :providerTxnNo, p.providerPaidAt = :providerPaidAt, p.failureReason = :failureReason "
            + "WHERE p.paymentRequestId = :paymentRequestId AND p.status = :expectedStatus")
    int updateSettlement(@Param("paymentRequestId") UUID paymentRequestId,
                        @Param("expectedStatus") String expectedStatus,
                        @Param("status") String status,
                        @Param("completedAt") Instant completedAt,
                        @Param("providerTxnNo") String providerTxnNo,
                        @Param("providerPaidAt") String providerPaidAt,
                        @Param("failureReason") String failureReason);

    /** RB-1: a genuine capture (not FREE) that cannot be fulfilled becomes a durable refund obligation. */
    @Modifying(clearAutomatically = true, flushAutomatically = true)
    @Query("UPDATE PaymentRequestEntity p SET p.status = 'REFUND_REQUIRED', p.failureReason = :reason "
            + "WHERE p.reservationId = :reservationId AND p.status = 'COMPLETED' AND p.amountCents > 0 AND p.provider <> 'FREE'")
    int markRefundRequiredIfCaptured(@Param("reservationId") UUID reservationId, @Param("reason") String reason);

    Optional<PaymentRequestEntity> findByPaymentRequestId(UUID paymentRequestId);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT p FROM PaymentRequestEntity p WHERE p.paymentRequestId = :paymentRequestId")
    Optional<PaymentRequestEntity> findByPaymentRequestIdForUpdate(@Param("paymentRequestId") UUID paymentRequestId);

    @Query("SELECT COALESCE(MAX(p.id), 0) FROM PaymentRequestEntity p")
    long latestPaymentId();

    @Query("SELECT p FROM PaymentRequestEntity p WHERE p.id > :afterId AND p.id <= :throughId AND p.provider = 'VNPAY' AND p.status = 'PENDING' "
            + "AND (p.createdAt <= :createdBefore OR p.payExpiresAt <= :expiresBefore) ORDER BY p.id")
    List<PaymentRequestEntity> findPendingPayments(@Param("createdBefore") Instant createdBefore,
            @Param("expiresBefore") Instant expiresBefore, @Param("afterId") long afterId, @Param("throughId") long throughId, Pageable page);

    @Query("SELECT p FROM PaymentRequestEntity p WHERE p.provider = 'VNPAY' AND p.status = 'FAILED' "
            + "AND p.failureReason = :reason AND p.completedAt >= :since AND p.id > :afterId AND p.id <= :throughId ORDER BY p.id")
    List<PaymentRequestEntity> findRecentFailedPayments(@Param("reason") String reason, @Param("since") Instant since,
            @Param("afterId") long afterId, @Param("throughId") long throughId, Pageable page);

    @Query("SELECT p FROM PaymentRequestEntity p WHERE p.provider = 'VNPAY' AND p.refundRequestId IS NOT NULL "
            + "AND p.refundRejected = false AND p.status IN ('COMPLETED', 'REFUND_REQUIRED') "
            + "AND p.refundRequestedAt <= :startedBefore AND p.id > :afterId AND p.id <= :throughId ORDER BY p.id")
    List<PaymentRequestEntity> findUnconfirmedRefunds(@Param("startedBefore") Instant startedBefore,
            @Param("afterId") long afterId, @Param("throughId") long throughId, Pageable page);

    @Query("SELECT p FROM PaymentRequestEntity p WHERE p.provider = 'VNPAY' AND p.status = 'REFUND_REQUIRED' "
            + "AND p.refundRequestId IS NULL AND p.id > :afterId AND p.id <= :throughId ORDER BY p.id")
    List<PaymentRequestEntity> findPaymentsAwaitingRefund(@Param("afterId") long afterId, @Param("throughId") long throughId, Pageable page);

    @Query(value = """
            SELECT p.* FROM payment_requests p
            WHERE p.status = 'COMPLETED' AND p.completed_at <= :completedBefore AND p.id > :afterId AND p.id <= :throughId
                AND EXISTS (SELECT 1 FROM tickets t WHERE t.reservation_id = p.reservation_id AND t.status = 'RESERVED')
            ORDER BY p.id LIMIT :limit
            """, nativeQuery = true)
    List<PaymentRequestEntity> findPaidReservationsAwaitingIssuance(@Param("completedBefore") Instant completedBefore,
            @Param("afterId") long afterId, @Param("throughId") long throughId, @Param("limit") int limit);

    @Query(value = """
            SELECT p.* FROM payment_requests p
            WHERE p.status = 'REFUNDED' AND p.id > :afterId AND p.id <= :throughId
                AND EXISTS (SELECT 1 FROM tickets t WHERE t.reservation_id = p.reservation_id
                    AND t.status IN ('RESERVED', 'ISSUED'))
            ORDER BY p.id LIMIT :limit
            """, nativeQuery = true)
    List<PaymentRequestEntity> findRefundedReservationsAwaitingRevocation(@Param("afterId") long afterId,
            @Param("throughId") long throughId, @Param("limit") int limit);

    @Query("SELECT p.status FROM PaymentRequestEntity p WHERE p.reservationId = :reservationId")
    Optional<String> findStatusByReservationId(@Param("reservationId") UUID reservationId);
}

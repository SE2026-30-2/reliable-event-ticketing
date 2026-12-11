package com.ticketing.catalog.application.port;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

/** Payment decisions used by catalog while it holds the reservation lock. */
public interface ReservationPaymentGuardPort {
    boolean protectsFromCancellation(UUID reservationId);

    boolean allowsIssuing(UUID reservationId);

    /**
     * RB-1: records a captured-but-unfulfillable payment as REFUND_REQUIRED (durable, actionable obligation).
     * Returns false when the payment is not a real capture (e.g. FREE, amount 0). Caller holds the reservation lock.
     */
    boolean markCapturedForRefund(UUID reservationId, String reason);

    long latestPaymentId();

    List<ReservationCandidate> findPaidReservationsAwaitingIssuance(Instant completedBefore, long afterId, long throughId, int limit);

    List<ReservationCandidate> findRefundedReservationsAwaitingRevocation(long afterId, long throughId, int limit);

    record ReservationCandidate(long paymentId, UUID reservationId) {
    }
}

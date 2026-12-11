package com.ticketing.catalog.application.port;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

/** Payment decisions used by catalog while it holds the reservation lock. */
public interface ReservationPaymentGuardPort {
    boolean protectsFromCancellation(UUID reservationId);

    boolean allowsIssuing(UUID reservationId);

    /** The reservation's payment status name (PENDING, COMPLETED, FAILED, REFUND_REQUIRED, REFUNDED), if it has a payment. */
    java.util.Optional<String> paymentStatus(UUID reservationId);

    /**
     * RB-1: records a captured-but-unfulfillable payment as REFUND_REQUIRED (durable, actionable obligation).
     * Returns false when the payment is not a real capture (e.g. FREE, amount 0). Caller holds the reservation lock.
     */
    boolean markCapturedForRefund(UUID reservationId, String reason);

    /**
     * Holds the expiry sweep may release: RESERVED, and either lapsed ({@code now >= expiresAt}) or belonging to a
     * CANCELLED event, with no PENDING/COMPLETED payment (REFUND_REQUIRED does not protect a hold). Keyset-paged by the
     * reservation's anchor ticket id so protected holds can never starve eligible ones. Candidates only: the release
     * use case re-verifies everything under locks.
     */
    List<HoldCandidate> findReleasableHolds(Instant now, long afterAnchorId, int limit);

    long latestPaymentId();

    List<ReservationCandidate> findPaidReservationsAwaitingIssuance(Instant completedBefore, long afterId, long throughId, int limit);

    List<ReservationCandidate> findRefundedReservationsAwaitingRevocation(long afterId, long throughId, int limit);

    record HoldCandidate(UUID reservationId, long anchorId) {
    }

    record ReservationCandidate(long paymentId, UUID reservationId) {
    }
}

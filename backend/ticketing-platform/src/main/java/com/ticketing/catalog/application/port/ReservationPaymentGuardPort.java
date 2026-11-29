package com.ticketing.catalog.application.port;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

/** Payment decisions used by catalog while it holds the reservation lock. */
public interface ReservationPaymentGuardPort {
    boolean protectsFromCancellation(UUID reservationId);

    boolean allowsIssuing(UUID reservationId);

    long latestPaymentId();

    List<ReservationCandidate> findPaidReservationsAwaitingIssuance(Instant completedBefore, long afterId, long throughId, int limit);

    List<ReservationCandidate> findRefundedReservationsAwaitingRevocation(long afterId, long throughId, int limit);

    record ReservationCandidate(long paymentId, UUID reservationId) {
    }
}

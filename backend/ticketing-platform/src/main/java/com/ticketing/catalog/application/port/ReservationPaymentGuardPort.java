package com.ticketing.catalog.application.port;

import java.util.UUID;

/** Payment decisions used by catalog while it holds the reservation lock. */
public interface ReservationPaymentGuardPort {
    boolean protectsFromCancellation(UUID reservationId);

    boolean allowsIssuing(UUID reservationId);
}

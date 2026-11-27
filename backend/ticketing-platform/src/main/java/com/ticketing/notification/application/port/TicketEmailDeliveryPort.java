package com.ticketing.notification.application.port;

import java.util.UUID;

public interface TicketEmailDeliveryPort {
    /**
     * Claims a ticket email event in the caller's transaction. Commit after SMTP succeeds, or
     * roll back the claim so Kafka can retry. A distinct resend event has its own claim.
     */
    boolean claim(UUID eventId);
}

package com.ticketing.notification.application.port;

public interface AccountEmailDeliveryPort {
    /** Claims an account email in the caller's transaction. The claim rolls back if SMTP fails. */
    boolean claim(String eventId);
}

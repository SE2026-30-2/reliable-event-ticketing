package com.ticketing.payment.application.port;

import java.util.UUID;

/**
 * @param emailVerified current (Identity authority) verification state of the requester. The shorter constructors
 *                      are for trusted internal callers/tests and assume verified; the web layer always passes the
 *                      real value (or true only when ticketing.require-verified-email is disabled for demos).
 */
public record CreatePaymentRequestCommand(String requesterEmail, UUID reservationId, String forceOutcome, String clientIp,
                                          boolean emailVerified) {

    public CreatePaymentRequestCommand(String requesterEmail, UUID reservationId, String forceOutcome, String clientIp) {
        this(requesterEmail, reservationId, forceOutcome, clientIp, true);
    }

    public CreatePaymentRequestCommand(String requesterEmail, UUID reservationId, String forceOutcome) {
        this(requesterEmail, reservationId, forceOutcome, null, true);
    }
}

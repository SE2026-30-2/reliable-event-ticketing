package com.ticketing.notification.application.service;

import com.ticketing.notification.application.port.EmailSenderPort.OutboundEmail;
import com.ticketing.notification.application.port.NotificationDeliveryPort.Due;
import com.ticketing.notification.application.port.TicketEmailSourcePort;
import com.ticketing.notification.infrastructure.qr.QrImageRenderer;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;
import org.springframework.web.util.HtmlUtils;

import java.time.Clock;
import java.util.Map;
import java.util.Optional;

/**
 * Turns a delivery row into an e-mail at SEND time, from current data. Returns a skip reason instead when the message is no longer
 * appropriate (ticket not ISSUED any more, event cancelled, offer expired). User-supplied text is HTML-escaped in HTML bodies.
 */
@Component
@RequiredArgsConstructor
public class NotificationRenderer {

    public record Rendered(OutboundEmail email, String skipReason) {
        static Rendered of(OutboundEmail e) {
            return new Rendered(e, null);
        }

        static Rendered skip(String reason) {
            return new Rendered(null, reason);
        }
    }

    private static final String QR_CID = "qrcode";

    private final TicketEmailSourcePort tickets;
    private final QrImageRenderer qr;
    private final Clock clock;
    private final com.ticketing.notification.application.port.TokenSealerPort sealer;

    @Value("${frontend.base-url:http://localhost:5173}")
    private String frontendBaseUrl;
    @Value("${notification.mail.verification.subject}")
    private String verificationSubject;
    @Value("${notification.mail.verification.body-template}")
    private String verificationBody;
    @Value("${notification.mail.verification.link-template}")
    private String verificationLink;
    @Value("${notification.mail.password-reset.subject}")
    private String resetSubject;
    @Value("${notification.mail.password-reset.body-template}")
    private String resetBody;
    @Value("${notification.mail.password-reset.link-template}")
    private String resetLink;
    @Value("${notification.mail.ticket-issued.subject}")
    private String ticketSubject;
    @Value("${notification.mail.ticket-issued.body-template}")
    private String ticketBody;
    @Value("${notification.mail.ticket-voided.subject}")
    private String voidedSubject;
    @Value("${notification.mail.ticket-voided.body-template}")
    private String voidedBody;
    @Value("${notification.mail.waitlist-offered.subject}")
    private String waitlistSubject;
    @Value("${notification.mail.waitlist-offered.body-template}")
    private String waitlistBody;
    @Value("${notification.mail.event-cancelled.subject:Reliable Event Ticketing: An event has been cancelled}")
    private String cancelledSubject;
    @Value("${notification.mail.event-cancelled.body-template:Hi %s,\\n\\nThe event \"%s\" has been cancelled by its organizer.\\n\\nReason: %s\\n\\nIf you paid for a ticket, any refund is handled separately and its progress is shown in your ticket history; this email is not a confirmation that a refund has been made. If you have questions, please contact the event organizer.\\n\\nBest regards,\\nReliable Event Ticketing}")
    private String cancelledBody;

    public Rendered render(Due d) {
        Map<String, String> p = d.payload();
        String name = StringUtils.hasText(p.get("name")) ? p.get("name") : "there";
        return switch (d.type()) {
            case EMAIL_VERIFICATION -> Rendered.of(OutboundEmail.text(d.recipient(), verificationSubject,
                    String.format(verificationBody, name, String.format(verificationLink, sealer.open("EMAIL_VERIFICATION", d.dedupKey().substring("EMAIL_VERIFICATION:".length()), d.recipient(), p.get("token")))), d.deliveryId().toString()));
            case PASSWORD_RESET -> Rendered.of(OutboundEmail.text(d.recipient(), resetSubject,
                    String.format(resetBody, name, String.format(resetLink, sealer.open("PASSWORD_RESET", d.dedupKey().substring("PASSWORD_RESET:".length()), d.recipient(), p.get("token")))), d.deliveryId().toString()));
            case TICKET_ISSUED, TICKET_RESEND -> ticket(d, name);
            case TICKET_VOIDED -> {
                String what = switch (String.valueOf(p.get("status"))) {
                    case "REFUNDED" -> "has been refunded";
                    case "TRANSFERRED" -> "has been transferred to another account";
                    default -> "has been cancelled";
                };
                String reason = StringUtils.hasText(p.get("reason")) ? p.get("reason") : "no reason given";
                yield Rendered.of(OutboundEmail.text(d.recipient(), voidedSubject,
                        String.format(voidedBody, name, what, reason), d.deliveryId().toString()));
            }
            case WAITLIST_OFFERED -> {
                String link = frontendBaseUrl + "/checkout/" + p.get("reservationId");
                String until = StringUtils.hasText(p.get("expiresAt")) ? p.get("expiresAt") : "a few minutes";
                yield Rendered.of(OutboundEmail.text(d.recipient(), waitlistSubject,
                        String.format(waitlistBody, name, Integer.parseInt(p.getOrDefault("ticketCount", "1")),
                                p.getOrDefault("eventName", ""), until, link), d.deliveryId().toString()));
            }
            case EVENT_CANCELLED -> {
                String reason = StringUtils.hasText(p.get("reason")) ? p.get("reason") : "no reason given";
                yield Rendered.of(OutboundEmail.text(d.recipient(), cancelledSubject,
                        String.format(cancelledBody, name, p.getOrDefault("eventName", ""), reason), d.deliveryId().toString()));
            }
        };
    }

    private Rendered ticket(Due d, String name) {
        Optional<TicketEmailSourcePort.TicketMailView> view = d.ticketId() == null ? Optional.empty() : tickets.find(d.ticketId());
        if (view.isEmpty()) {
            return Rendered.skip("TICKET_NOT_FOUND");
        }
        var t = view.get();
        if (!"ISSUED".equals(t.ticketStatus()) || !StringUtils.hasText(t.qrPayload())) {
            return Rendered.skip("TICKET_NOT_ISSUED");
        }
        if ("CANCELLED".equals(t.eventStatus())) {
            return Rendered.skip("EVENT_CANCELLED");
        }
        String body = String.format(ticketBody, HtmlUtils.htmlEscape(name), QR_CID, HtmlUtils.htmlEscape(t.eventName()),
                t.startsAt(), HtmlUtils.htmlEscape(t.venue() == null ? "" : t.venue()));
        return Rendered.of(new OutboundEmail(d.recipient(), ticketSubject, body, true, QR_CID, qr.renderPng(t.qrPayload()),
                d.deliveryId().toString()));
    }
}

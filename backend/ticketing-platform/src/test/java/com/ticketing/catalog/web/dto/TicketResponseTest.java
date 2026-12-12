package com.ticketing.catalog.web.dto;

import com.ticketing.catalog.application.port.TicketAvailability;
import com.ticketing.catalog.domain.exception.InvalidTicketStatusTransitionException;
import com.ticketing.catalog.domain.exception.TicketNotTransferableException;
import com.ticketing.catalog.domain.model.Ticket;
import com.ticketing.catalog.domain.model.TicketStatus;
import com.ticketing.shared.web.error.GlobalExceptionHandler;
import org.junit.jupiter.api.Test;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

/** QR-disclosure projections (F6-05 / OI-B06-07) and stable error codes (F6-10 contract). */
class TicketResponseTest {

    private static Ticket ticket(TicketStatus s, String reason) {
        return Ticket.builder().ticketId(UUID.randomUUID()).status(s).statusReason(reason).qrPayload("SECRET-QR").ownerEmail("o@x.com")
                .holderEmail("h@x.com").source("PURCHASE").build();
    }

    private static TicketAvailability avail(boolean qr) {
        return new TicketAvailability(qr, qr, qr, qr, qr ? null : "EVENT_CANCELLED", null, 1, false, false);
    }

    @Test void ownerSeesTheCredentialOnlyWhenTheServerAllowsIt() {
        assertThat(TicketResponse.forOwner(ticket(TicketStatus.ISSUED, null), avail(true), false).qrPayload()).isEqualTo("SECRET-QR");
        assertThat(TicketResponse.forOwner(ticket(TicketStatus.ISSUED, null), avail(false), false).qrPayload()).isNull();
        assertThat(TicketResponse.forOwner(ticket(TicketStatus.ISSUED, null), null, false).qrPayload()).isNull();
    }

    @Test void managersNeverReceiveTheCredential() {
        assertThat(TicketResponse.forManager(ticket(TicketStatus.ISSUED, null), avail(true)).qrPayload()).isNull();
        assertThat(TicketResponse.from(ticket(TicketStatus.ISSUED, null)).qrPayload()).isNull();
    }

    @Test void ownersGetANeutralReasonThatNeverLeaksTheRecipientOrTheAdminText() {
        for (TicketStatus s : new TicketStatus[]{TicketStatus.TRANSFERRED, TicketStatus.VOID, TicketStatus.REFUNDED}) {
            String reason = TicketResponse.forOwner(ticket(s, "transferred to friend@x.com / fraud suspected [by admin@x.com]"), avail(false), false).statusReason();
            assertThat(reason).doesNotContain("@").doesNotContain("fraud");
        }
        // managers keep the audit text
        assertThat(TicketResponse.forManager(ticket(TicketStatus.VOID, "fraud [by admin@x.com]"), avail(false)).statusReason()).contains("fraud");
    }

    @Test void conflictsCarryAStableCodeSeparateFromTheMessage() {
        var h = new GlobalExceptionHandler();
        var r = h.handleNotTransferable(new TicketNotTransferableException(TicketNotTransferableException.TRANSFER_CLOSED, "closed"));
        assertThat(r.getStatusCode().value()).isEqualTo(409);
        assertThat(r.getBody().code()).isEqualTo("TRANSFER_CLOSED");
        var t = h.handleInvalidTransition(new InvalidTicketStatusTransitionException(UUID.randomUUID(), TicketStatus.VOID, TicketStatus.VOID));
        assertThat(t.getBody().code()).isEqualTo("ILLEGAL_STATUS_TRANSITION");
    }
}

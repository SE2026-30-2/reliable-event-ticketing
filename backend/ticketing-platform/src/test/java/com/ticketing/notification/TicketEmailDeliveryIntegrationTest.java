package com.ticketing.notification;

import com.ticketing.notification.application.port.EmailSenderPort;
import com.ticketing.notification.application.service.TicketNotificationApplicationService;
import com.ticketing.notification.infrastructure.messaging.TicketEventListener;
import com.ticketing.notification.infrastructure.messaging.dto.TicketIssuedEvent;
import com.ticketing.notification.infrastructure.messaging.dto.TicketResendRequestedEvent;
import com.ticketing.notification.infrastructure.persistence.TicketEmailDeliveryAdapter;
import com.ticketing.notification.infrastructure.qr.QrImageRenderer;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.jdbc.JdbcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mail.MailSendException;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

@JdbcTest(properties = "spring.datasource.url=jdbc:h2:mem:ticket_email_delivery;MODE=PostgreSQL;DB_CLOSE_DELAY=-1")
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Import({TicketEventListener.class, TicketNotificationApplicationService.class,
        TicketEmailDeliveryAdapter.class, QrImageRenderer.class})
@Sql(scripts = "/db/migration/V12__ticket_email_deliveries.sql", executionPhase = Sql.ExecutionPhase.BEFORE_TEST_CLASS)
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class TicketEmailDeliveryIntegrationTest {
    @Autowired
    private TicketEventListener listener;

    @Autowired
    private JdbcTemplate jdbc;

    @MockBean
    private EmailSenderPort mail;

    @Test
    void smtpFailureReachesKafkaAndTheSameEventCanSucceedOnRedelivery() {
        TicketIssuedEvent event = issuedEvent();
        doThrow(new MailSendException("SMTP unavailable")).doNothing().when(mail)
                .sendWithInlineImage(anyString(), anyString(), anyString(), any(byte[].class), anyString());

        assertThatThrownBy(() -> listener.onTicketIssued(event)).isInstanceOf(MailSendException.class);
        assertThat(deliveryCount(event.eventId())).isZero();

        listener.onTicketIssued(event);
        listener.onTicketIssued(event);

        assertThat(deliveryCount(event.eventId())).isEqualTo(1);
        verify(mail, times(2)).sendWithInlineImage(anyString(), anyString(), anyString(), any(byte[].class), anyString());
    }

    @Test
    void anExplicitResendForTheSameTicketUsesItsOwnEventId() {
        TicketIssuedEvent issued = issuedEvent();
        var resend = new TicketResendRequestedEvent(UUID.randomUUID(), issued.ticketId(), issued.eventIdFk(),
                issued.ticketTypeId(), issued.holderName(), issued.holderEmail(), issued.qrPayload(),
                issued.validFrom(), issued.validUntil(), issued.issuedAt());

        listener.onTicketIssued(issued);
        listener.onTicketResendRequested(resend);
        listener.onTicketResendRequested(resend);

        assertThat(deliveryCount(issued.eventId())).isEqualTo(1);
        assertThat(deliveryCount(resend.eventId())).isEqualTo(1);
        verify(mail, times(2)).sendWithInlineImage(anyString(), anyString(), anyString(), any(byte[].class), anyString());
    }

    @Test
    void concurrentRedeliveriesSendOnlyOneEmail() throws Exception {
        TicketIssuedEvent event = issuedEvent();
        var start = new CyclicBarrier(2);
        try (var workers = Executors.newFixedThreadPool(2)) {
            var first = workers.submit(() -> {
                start.await(10, TimeUnit.SECONDS);
                listener.onTicketIssued(event);
                return null;
            });
            var second = workers.submit(() -> {
                start.await(10, TimeUnit.SECONDS);
                listener.onTicketIssued(event);
                return null;
            });
            first.get(10, TimeUnit.SECONDS);
            second.get(10, TimeUnit.SECONDS);
        }

        assertThat(deliveryCount(event.eventId())).isEqualTo(1);
        verify(mail).sendWithInlineImage(anyString(), anyString(), anyString(), any(byte[].class), anyString());
    }

    private int deliveryCount(UUID eventId) {
        return jdbc.queryForObject("SELECT count(*) FROM ticket_email_deliveries WHERE event_id = ?", Integer.class, eventId);
    }

    private static TicketIssuedEvent issuedEvent() {
        Instant now = Instant.now();
        return new TicketIssuedEvent(UUID.randomUUID(), UUID.randomUUID(), UUID.randomUUID(), UUID.randomUUID(),
                "Buyer", "buyer@example.test", "signed-qr-payload", now, now.plusSeconds(3600), now);
    }
}

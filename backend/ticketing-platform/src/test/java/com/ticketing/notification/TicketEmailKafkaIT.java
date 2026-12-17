package com.ticketing.notification;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ticketing.TestcontainersConfiguration;
import com.ticketing.notification.application.port.EmailSenderPort;
import com.ticketing.notification.domain.event.EmailVerificationRequestedEvent;
import com.ticketing.notification.domain.event.PasswordResetRequestedEvent;
import com.ticketing.notification.infrastructure.messaging.dto.TicketIssuedEvent;
import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.test.utils.KafkaTestUtils;
import org.springframework.mail.MailSendException;
import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.contains;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.atLeast;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

/** Runs against PostgreSQL and Kafka via Docker: ./mvnw -Dtest=TicketEmailKafkaIT test. */
// Close this class's Spring context (and with it its PostgreSQL/Kafka Testcontainers) as soon as the class finishes, so only
// one set of containers is alive at a time instead of one per cached context until the JVM exits.
@org.springframework.test.annotation.DirtiesContext(classMode = org.springframework.test.annotation.DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(properties = {
        "spring.flyway.enabled=true",
        "spring.jpa.hibernate.ddl-auto=validate",
        "spring.kafka.listener.auto-startup=true",
        "spring.kafka.consumer.auto-offset-reset=earliest"
})
@Import({TestcontainersConfiguration.class, TicketEmailKafkaIT.KafkaTestConfig.class})
class TicketEmailKafkaIT {
    private static final String ISSUED_TOPIC = "ticket-issued";
    private static final String DLT_TOPIC = ISSUED_TOPIC + ".DLT";
    private static final String VERIFICATION_TOPIC = "email-verification-requested";
    private static final String RESET_TOPIC = "password-reset-requested";
    private static final String RESET_DLT_TOPIC = RESET_TOPIC + ".DLT";
    private static final String NOTIFICATION_GROUP = "ticketing-platform-notification";

    @Autowired
    private KafkaTemplate<String, String> producer;

    @Autowired
    private KafkaContainer kafka;

    @Autowired
    private ObjectMapper json;

    @Autowired
    private JdbcTemplate jdbc;

    @MockBean
    private EmailSenderPort mail;

    @Test
    void kafkaRetriesTransientSmtpFailureAndSkipsAnAcknowledgedDuplicate() throws Exception {
        TicketIssuedEvent event = ticketIssued();
        doThrow(new MailSendException("simulated SMTP outage")).doNothing().when(mail)
                .sendWithInlineImage(eq(event.holderEmail()), anyString(), anyString(), any(byte[].class), eq("qrcode"));
        String payload = json.writeValueAsString(event);

        publish(event, payload);
        await().atMost(Duration.ofSeconds(25)).untilAsserted(() ->
                assertThat(deliveryCount(event.eventId())).isEqualTo(1));

        awaitNotificationOffset(publish(event, payload));

        assertThat(deliveryCount(event.eventId())).isEqualTo(1);
        verify(mail, times(2))
                .sendWithInlineImage(eq(event.holderEmail()), anyString(), anyString(), any(byte[].class), eq("qrcode"));
    }

    @Test
    void kafkaRoutesPersistentSmtpFailureToDltAndLeavesTheEventUnsent() throws Exception {
        TicketIssuedEvent event = ticketIssued();
        doThrow(new MailSendException("simulated persistent SMTP outage")).when(mail)
                .sendWithInlineImage(eq(event.holderEmail()), anyString(), anyString(), any(byte[].class), eq("qrcode"));
        String payload = json.writeValueAsString(event);
        var dltPartition = new TopicPartition(DLT_TOPIC, 0);

        try (var consumer = new KafkaConsumer<>(Map.of(
                "bootstrap.servers", kafka.getBootstrapServers(),
                "default.api.timeout.ms", 5_000),
                new StringDeserializer(), new StringDeserializer())) {
            consumer.assign(List.of(dltPartition));
            consumer.seekToBeginning(List.of(dltPartition));
            publish(event, payload);

            var failed = KafkaTestUtils.getSingleRecord(consumer, DLT_TOPIC, Duration.ofSeconds(70));
            assertThat(failed.key()).isEqualTo(event.ticketId().toString());
            assertThat(failed.value()).isEqualTo(payload);
        }

        assertThat(deliveryCount(event.eventId())).isZero();
        verify(mail, atLeast(2))
                .sendWithInlineImage(eq(event.holderEmail()), anyString(), anyString(), any(byte[].class), eq("qrcode"));
    }

    @Test
    void accountVerificationRetriesSmtpFailureAndSuppressesADuplicate() throws Exception {
        String eventId = UUID.randomUUID().toString();
        String email = eventId + "@example.test";
        String payload = json.writeValueAsString(new EmailVerificationRequestedEvent(eventId, email, "Buyer", "verify-test"));
        doThrow(new MailSendException("simulated SMTP outage")).doNothing().when(mail)
                .send(eq(email), anyString(), contains("/verify-email?token=verify-test"));

        send(VERIFICATION_TOPIC, eventId, payload);
        await().atMost(Duration.ofSeconds(25)).untilAsserted(() ->
                assertThat(accountDeliveryCount(eventId)).isEqualTo(1));
        awaitNotificationOffset(send(VERIFICATION_TOPIC, eventId, payload));

        verify(mail, times(2)).send(eq(email), anyString(), anyString());
        assertThat(accountDeliveryCount(eventId)).isEqualTo(1);
    }

    @Test
    void passwordResetReachesTheDltAndCanBeDeliveredAfterSmtpRecovers() throws Exception {
        String eventId = UUID.randomUUID().toString();
        String email = eventId + "@example.test";
        String payload = json.writeValueAsString(new PasswordResetRequestedEvent(eventId, email, "Buyer", "reset-test"));
        doThrow(new MailSendException("simulated persistent SMTP outage")).when(mail)
                .send(eq(email), anyString(), contains("/reset-password?token=reset-test"));
        var partition = new TopicPartition(RESET_DLT_TOPIC, 0);
        try (var consumer = new KafkaConsumer<>(Map.of("bootstrap.servers", kafka.getBootstrapServers(),
                "default.api.timeout.ms", 5_000), new StringDeserializer(), new StringDeserializer())) {
            consumer.assign(List.of(partition));
            consumer.seekToBeginning(List.of(partition));
            send(RESET_TOPIC, eventId, payload);
            var failed = KafkaTestUtils.getSingleRecord(consumer, RESET_DLT_TOPIC, Duration.ofSeconds(70));
            assertThat(failed.key()).isEqualTo(eventId);
            assertThat(failed.value()).isEqualTo(payload);
        }

        assertThat(accountDeliveryCount(eventId)).isZero();
        verify(mail, atLeast(2)).send(eq(email), anyString(), anyString());
        org.mockito.Mockito.doNothing().when(mail).send(eq(email), anyString(), anyString());
        awaitNotificationOffset(send(RESET_TOPIC, eventId, payload));
        assertThat(accountDeliveryCount(eventId)).isEqualTo(1);
    }

    private RecordMetadata publish(TicketIssuedEvent event, String payload) throws Exception {
        return send(ISSUED_TOPIC, event.ticketId().toString(), payload);
    }

    private RecordMetadata send(String topic, String key, String payload) throws Exception {
        return producer.send(topic, key, payload).get(10, TimeUnit.SECONDS).getRecordMetadata();
    }

    private void awaitNotificationOffset(RecordMetadata record) {
        var partition = new TopicPartition(record.topic(), record.partition());
        try (var admin = AdminClient.create(Map.of("bootstrap.servers", kafka.getBootstrapServers()))) {
            await().atMost(Duration.ofSeconds(20)).untilAsserted(() -> {
                var offsets = admin.listConsumerGroupOffsets(NOTIFICATION_GROUP)
                        .partitionsToOffsetAndMetadata().get(5, TimeUnit.SECONDS);
                assertThat(offsets).containsKey(partition);
                assertThat(offsets.get(partition).offset()).isGreaterThan(record.offset());
            });
        }
    }

    private int deliveryCount(UUID eventId) {
        return jdbc.queryForObject("SELECT count(*) FROM ticket_email_deliveries WHERE event_id = ?", Integer.class, eventId);
    }

    private int accountDeliveryCount(String eventId) {
        return jdbc.queryForObject("SELECT count(*) FROM account_email_deliveries WHERE event_id = ?", Integer.class, eventId);
    }

    private static TicketIssuedEvent ticketIssued() {
        Instant now = Instant.now();
        UUID eventId = UUID.randomUUID();
        return new TicketIssuedEvent(eventId, UUID.randomUUID(), UUID.randomUUID(), UUID.randomUUID(),
                "Buyer", "buyer-" + eventId + "@example.test", "signed-qr-payload", now, now.plusSeconds(3600), now);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class KafkaTestConfig {
        @Bean
        @ServiceConnection
        KafkaContainer kafka() {
            return new KafkaContainer(DockerImageName.parse("confluentinc/cp-kafka:7.5.0"));
        }

        @Bean
        NewTopic ticketIssued() {
            return new NewTopic(ISSUED_TOPIC, 1, (short) 1);
        }

        @Bean
        NewTopic ticketIssuedDlt() {
            return new NewTopic(DLT_TOPIC, 1, (short) 1);
        }

        @Bean
        NewTopic verificationRequested() {
            return new NewTopic(VERIFICATION_TOPIC, 1, (short) 1);
        }

        @Bean
        NewTopic resetRequested() {
            return new NewTopic(RESET_TOPIC, 1, (short) 1);
        }

        @Bean
        NewTopic resetRequestedDlt() {
            return new NewTopic(RESET_DLT_TOPIC, 1, (short) 1);
        }
    }
}

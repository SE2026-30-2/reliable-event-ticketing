package com.ticketing;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpServer;
import com.ticketing.catalog.application.port.CreateEventCommand;
import com.ticketing.catalog.application.port.CreateEventUseCase;
import com.ticketing.catalog.application.port.CreateTicketTypeCommand;
import com.ticketing.catalog.application.port.CreateTicketTypeUseCase;
import com.ticketing.catalog.application.port.GetTicketUseCase;
import com.ticketing.catalog.application.port.ReserveTicketCommand;
import com.ticketing.catalog.application.port.ReserveTicketUseCase;
import com.ticketing.catalog.domain.model.TicketStatus;
import com.ticketing.catalog.infrastructure.scheduling.ExpireReservationsJob;
import com.ticketing.catalog.infrastructure.security.TicketQrSigner;
import com.ticketing.checkin.application.port.RegisterDeviceCommand;
import com.ticketing.checkin.application.port.RegisterDeviceUseCase;
import com.ticketing.payment.application.port.CreatePaymentRequestCommand;
import com.ticketing.payment.application.port.CreatePaymentRequestUseCase;
import com.ticketing.payment.application.port.OnlinePaymentUseCase;
import com.ticketing.payment.domain.model.PaymentRequest;
import com.ticketing.payment.infrastructure.vnpay.VnpaySigner;
import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.TopicPartition;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.mock.mockito.SpyBean;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.config.KafkaListenerEndpointRegistry;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.TestPropertySource;
import org.springframework.web.util.UriComponentsBuilder;
import org.testcontainers.containers.KafkaContainer;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.time.Duration;
import java.time.Instant;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.when;

// Close this class's Spring context (and with it its PostgreSQL/Kafka Testcontainers) as soon as the class finishes, so only
// one set of containers is alive at a time instead of one per cached context until the JVM exits.
@org.springframework.test.annotation.DirtiesContext(classMode = org.springframework.test.annotation.DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import({TestcontainersConfiguration.class, VnpayPaymentFlowIT.KafkaTestConfig.class, PaymentRecoveryIT.DltTopic.class})
@TestPropertySource(properties = {
        "server.address=127.0.0.1",
        "management.health.mail.enabled=false",
        "spring.flyway.enabled=true",
        "spring.jpa.hibernate.ddl-auto=validate",
        "spring.kafka.listener.auto-startup=true",
        "spring.kafka.consumer.auto-offset-reset=earliest",
        "ticketing.payment.provider=vnpay",
        "ticketing.payment.vnpay.tmn-code=TMN",
        "ticketing.payment.vnpay.hash-secret=LOCAL-TEST-SECRET",
        "ticketing.payment.vnpay.return-url=http://localhost/return",
        "ticketing.payment.reconcile.interval-ms=3600000"
})
class PaymentRecoveryIT {
    private static final String BUYER = "runtime-buyer@example.test";
    private static final String ADMIN = "runtime-admin@example.test";
    private static final String ADMIN_TOKEN = "local-runtime-admin";
    private static final VnpaySigner VN_SIGNER = new VnpaySigner("LOCAL-TEST-SECRET");
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final List<String> RESPONSE = List.of("vnp_ResponseId", "vnp_Command", "vnp_ResponseCode",
            "vnp_Message", "vnp_TmnCode", "vnp_TxnRef", "vnp_Amount", "vnp_BankCode", "vnp_PayDate",
            "vnp_TransactionNo", "vnp_TransactionType", "vnp_TransactionStatus", "vnp_OrderInfo");
    private static final List<String> QUERY_RESPONSE = List.of("vnp_ResponseId", "vnp_Command", "vnp_ResponseCode",
            "vnp_Message", "vnp_TmnCode", "vnp_TxnRef", "vnp_Amount", "vnp_BankCode", "vnp_PayDate",
            "vnp_TransactionNo", "vnp_TransactionType", "vnp_TransactionStatus", "vnp_OrderInfo",
            "vnp_PromotionCode", "vnp_PromotionAmount");
    private static final Map<String, Boolean> PAID_AT_PROVIDER = new ConcurrentHashMap<>();
    private static final Map<String, Boolean> LOSE_FIRST_REFUND_ACK = new ConcurrentHashMap<>();
    private static final Map<String, Integer> QUERY_CALLS = new ConcurrentHashMap<>();
    private static final Map<String, Integer> REFUND_CALLS = new ConcurrentHashMap<>();
    private static final Map<String, Boolean> REFUNDED_AT_PROVIDER = new ConcurrentHashMap<>();
    private static final Map<String, Boolean> SHOW_REFUND_IN_QUERY = new ConcurrentHashMap<>();
    private static final Map<String, String> REFUND_REQUEST_IDS = new ConcurrentHashMap<>();
    private static final ExecutorService PROVIDER_THREADS = Executors.newVirtualThreadPerTaskExecutor();
    private static final HttpServer PROVIDER = startProvider();

    @TestConfiguration(proxyBeanMethods = false)
    static class DltTopic {
        @Bean
        NewTopic testPaymentCompletedDlt() {
            return new NewTopic("payment-completed.DLT", 1, (short) 1);
        }
    }

    @Autowired CreateEventUseCase events;
    @Autowired CreateTicketTypeUseCase types;
    @Autowired ReserveTicketUseCase reserve;
    @Autowired CreatePaymentRequestUseCase createPayment;
    @Autowired GetTicketUseCase tickets;
    @Autowired RegisterDeviceUseCase devices;
    @Autowired OnlinePaymentUseCase onlinePayment;
    @Autowired ExpireReservationsJob expire;
    @Autowired JdbcTemplate db;
    @Autowired TestRestTemplate http;
    @Autowired KafkaContainer kafka;
    @Autowired KafkaListenerEndpointRegistry listeners;
    @SpyBean TicketQrSigner qrSigner;
    @MockBean JwtDecoder jwtDecoder;
    /** Identity is not running in this test, so its authority lookup is substituted (CurrentAuthorityFilter stays active and
     * still runs on the refund route). The double answers like Identity for an ACTIVE account with the roles of the JWT. */
    @MockBean com.ticketing.shared.security.CurrentAuthorityClient authorityClient;
    @MockBean JavaMailSender mail;

    @DynamicPropertySource
    static void fakeGateway(DynamicPropertyRegistry registry) {
        registry.add("ticketing.payment.vnpay.api-url",
                () -> "http://127.0.0.1:" + PROVIDER.getAddress().getPort() + "/api");
    }

    @BeforeEach
    void setupTokens() {
        when(jwtDecoder.decode(ADMIN_TOKEN)).thenReturn(token(ADMIN_TOKEN, ADMIN, "ADMIN"));
        when(authorityClient.resolve(org.mockito.ArgumentMatchers.any(Jwt.class))).thenAnswer(invocation -> {
            Jwt jwt = invocation.getArgument(0);
            return new com.ticketing.shared.security.CurrentAuthority("ACTIVE", jwt.getClaimAsStringList("roles"), true);
        });
    }

    @AfterAll
    static void closeProvider() {
        PROVIDER.stop(0);
        PROVIDER_THREADS.shutdownNow();
    }

    @Test
    void reconciliationRefundsALateChargeWithNoIpn() {
        Order order = newOrder();
        db.update("UPDATE payment_requests SET pay_expires_at = now() - interval '10 minutes' WHERE txn_ref = ?", order.ref());
        onlinePayment.reconcile();
        await().atMost(Duration.ofSeconds(30)).untilAsserted(() -> assertThat(ticketStatus(order)).isEqualTo(TicketStatus.CANCELLED));
        assertThat(paymentStatus(order)).isEqualTo("FAILED");
        int initialCalls = QUERY_CALLS.get(order.ref());
        assertThat(initialCalls).isBetween(1, 3); // The gateway may retry a slow response.
        PAID_AT_PROVIDER.put(order.ref(), true);

        onlinePayment.reconcile();

        assertThat(QUERY_CALLS.get(order.ref())).isGreaterThan(initialCalls);
        assertThat(REFUND_CALLS.get(order.ref())).isEqualTo(1);
        assertThat(paymentStatus(order)).isEqualTo("REFUNDED");
        assertThat(ticketStatus(order)).isEqualTo(TicketStatus.CANCELLED);
    }

    @Test
    void refundWithLostAcknowledgementIsReconciledWithoutSubmittingAgain() {
        Order order = newOrder();
        sendSuccessfulIpn(order);
        await().atMost(Duration.ofSeconds(40)).untilAsserted(() -> assertThat(ticketStatus(order)).isEqualTo(TicketStatus.ISSUED));
        LOSE_FIRST_REFUND_ACK.put(order.ref(), true);
        String path = "/api/payment/requests/" + order.payment().getPaymentRequestId() + "/refund";

        assertThat(post(path, ADMIN_TOKEN).getStatusCode().value()).isEqualTo(409);
        assertThat(REFUNDED_AT_PROVIDER.get(order.ref())).isTrue();
        assertThat(paymentStatus(order)).isEqualTo("COMPLETED");
        UUID recordedId = db.queryForObject("SELECT refund_request_id FROM payment_requests WHERE txn_ref = ?",
                UUID.class, order.ref());
        assertThat(recordedId).isNotNull();
        assertThat(REFUND_REQUEST_IDS.get(order.ref())).isEqualTo(recordedId.toString().replace("-", ""));

        assertThat(post(path, ADMIN_TOKEN).getStatusCode().value()).isEqualTo(409);
        assertThat(REFUND_CALLS.get(order.ref())).isEqualTo(1);
        assertThat(paymentStatus(order)).isEqualTo("COMPLETED");

        SHOW_REFUND_IN_QUERY.put(order.ref(), true);
        db.update("UPDATE payment_requests SET refund_requested_at = now() - interval '1 minute' WHERE txn_ref = ?",
                order.ref());
        onlinePayment.reconcile();

        assertThat(REFUND_CALLS.get(order.ref())).isEqualTo(1);
        assertThat(paymentStatus(order)).isEqualTo("REFUNDED");
        assertThat(ticketStatus(order)).isEqualTo(TicketStatus.REFUNDED);
        assertThat(cacheVoided(order)).isTrue();
    }

    @Test
    void concurrentRefundsWithoutATicketRowSubmitOnlyOnce() throws Exception {
        Order order = newOrder();
        db.update("DELETE FROM tickets WHERE ticket_id = ?", order.ticketId());
        db.update("UPDATE payment_requests SET status = 'COMPLETED', completed_at = now() WHERE txn_ref = ?", order.ref());
        String path = "/api/payment/requests/" + order.payment().getPaymentRequestId() + "/refund";
        var callers = new CyclicBarrier(2);
        try (var executor = Executors.newFixedThreadPool(2)) {
            var first = executor.submit(() -> {
                callers.await(5, TimeUnit.SECONDS);
                return post(path, ADMIN_TOKEN).getStatusCode().value();
            });
            var second = executor.submit(() -> {
                callers.await(5, TimeUnit.SECONDS);
                return post(path, ADMIN_TOKEN).getStatusCode().value();
            });
            assertThat(List.of(first.get(25, TimeUnit.SECONDS), second.get(25, TimeUnit.SECONDS)))
                    .containsExactlyInAnyOrder(200, 409);
        }
        assertThat(REFUND_CALLS.get(order.ref())).isEqualTo(1);
        assertThat(paymentStatus(order)).isEqualTo("REFUNDED");
    }

    @Test
    void reconciliationIssuesAPaidReservationAfterKafkaMovesTheEventToDlt() {
        Order order = newOrder();
        db.update("UPDATE tickets SET reservation_expires_at = now() - interval '1 minute' WHERE reservation_id = ?",
                order.payment().getReservationId());
        var signerUnavailable = new AtomicBoolean(true);
        doAnswer(invocation -> {
            if (signerUnavailable.get()) {
                throw new IllegalStateException("injected QR signing outage for this fixture");
            }
            return invocation.callRealMethod();
        }).when(qrSigner).sign(argThat(claims -> claims.ticketId().equals(order.ticketId())));
        sendSuccessfulIpn(order);

        TopicPartition dlt = new TopicPartition("payment-completed.DLT", 0);
        try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(Map.of(
                "bootstrap.servers", kafka.getBootstrapServers(),
                "key.deserializer", "org.apache.kafka.common.serialization.StringDeserializer",
                "value.deserializer", "org.apache.kafka.common.serialization.StringDeserializer",
                "default.api.timeout.ms", "5000"))) {
            consumer.assign(List.of(dlt));
            consumer.seekToBeginning(List.of(dlt));
            await().pollInSameThread().atMost(Duration.ofSeconds(65)).until(() -> {
                for (var record : consumer.poll(Duration.ofMillis(500))) {
                    if (record.value().contains(order.payment().getReservationId().toString())) {
                        return true;
                    }
                }
                return false;
            });
        }
        assertThat(ticketStatus(order)).isEqualTo(TicketStatus.RESERVED);
        signerUnavailable.set(false);
        db.update("UPDATE payment_requests SET completed_at = now() - interval '2 minutes' WHERE txn_ref = ?",
                order.ref());
        expire.reconcileTicketState();
        expire.reconcileTicketState();

        assertThat(paymentStatus(order)).isEqualTo("COMPLETED");
        assertThat(ticketStatus(order)).isEqualTo(TicketStatus.ISSUED);
        Integer issued = db.queryForObject("SELECT count(*) FROM outbox_events WHERE aggregate_id = ? AND event_type = 'ticket-issued'",
                Integer.class, order.ticketId().toString());
        assertThat(issued).isEqualTo(1);
    }

    @Test
    void refundRevokesTicketsAndCheckinEvenWhenKafkaListenerIsPaused() {
        Order order = newOrder();
        sendSuccessfulIpn(order);
        await().atMost(Duration.ofSeconds(40)).untilAsserted(() -> assertThat(ticketStatus(order)).isEqualTo(TicketStatus.ISSUED));
        var refundListener = listeners.getListenerContainers().stream()
                .filter(container -> Arrays.asList(Objects.requireNonNull(container.getContainerProperties().getTopics())).contains("payment-refunded"))
                .findFirst().orElseThrow();
        refundListener.pause();
        try {
            await().atMost(Duration.ofSeconds(15)).until(refundListener::isContainerPaused);
            var response = post("/api/payment/requests/" + order.payment().getPaymentRequestId() + "/refund", ADMIN_TOKEN);
            assertThat(response.getStatusCode().value()).isEqualTo(200);
            assertThat(paymentStatus(order)).isEqualTo("REFUNDED");
            assertThat(ticketStatus(order)).isEqualTo(TicketStatus.REFUNDED);
            assertThat(cacheVoided(order)).isTrue();
            assertThat(checkin(order)).isEqualTo("TICKET_VOIDED");
        } finally {
            refundListener.resume();
        }
        await().atMost(Duration.ofSeconds(40)).untilAsserted(() -> {
            assertThat(ticketStatus(order)).isEqualTo(TicketStatus.REFUNDED);
            assertThat(cacheVoided(order)).isTrue();
        });
    }

    @Test
    void paidRefundFromThePreviousVersionIsRejectedBeforeTheCacheIsRepaired() {
        Order order = newOrder();
        sendSuccessfulIpn(order);
        await().atMost(Duration.ofSeconds(40)).untilAsserted(() -> assertThat(ticketStatus(order)).isEqualTo(TicketStatus.ISSUED));
        synchronized (expire) {
            db.update("UPDATE payment_requests SET status = 'REFUNDED', refunded_at = now() WHERE txn_ref = ?", order.ref());
            assertThat(cacheVoided(order)).isFalse();
            assertThat(checkin(order)).isEqualTo("TICKET_VOIDED");
            expire.reconcileTicketState();
        }
        assertThat(ticketStatus(order)).isEqualTo(TicketStatus.REFUNDED);
        assertThat(cacheVoided(order)).isTrue();
    }

    private String checkin(Order order) {
        var ticket = tickets.getTicket(order.ticketId());
        var device = devices.registerDevice(new RegisterDeviceCommand("Recovery test gate", ticket.getEventId(), ADMIN));
        HttpHeaders headers = new HttpHeaders();
        headers.set("X-Device-Key", device.plaintextApiKey());
        var scan = Map.of("qrPayload", ticket.getQrPayload(), "idempotencyKey", UUID.randomUUID().toString(),
                "clientCheckinAt", Instant.now().toString());
        var result = http.exchange("/api/checkin", HttpMethod.POST, new HttpEntity<>(scan, headers), JsonNode.class);
        assertThat(result.getStatusCode().value()).isEqualTo(200);
        return result.getBody().path("outcome").asText();
    }

    private static Jwt token(String value, String email, String role) {
        return Jwt.withTokenValue(value).header("alg", "RS256").subject(email).claim("email", email)
                .claim("roles", List.of(role)).issuedAt(Instant.now()).expiresAt(Instant.now().plusSeconds(900)).build();
    }

    private ResponseEntity<JsonNode> post(String path, String bearer) {
        HttpHeaders headers = new HttpHeaders();
        headers.setBearerAuth(bearer);
        return http.exchange(path, HttpMethod.POST, new HttpEntity<>(headers), JsonNode.class);
    }

    private Order newOrder() {
        var event = events.createEvent(new CreateEventCommand("Runtime fixture " + UUID.randomUUID(), "Isolated venue",
                Instant.now().plus(Duration.ofDays(30)), Instant.now().plus(Duration.ofDays(31))));
        var type = types.createTicketType(new CreateTicketTypeCommand(event.getEventId(), "GA", 5_000_000, 10,
                Instant.now().minusSeconds(60), Instant.now().plus(Duration.ofDays(32))));
        var reservation = reserve.reserveTickets(new ReserveTicketCommand(BUYER, type.getTicketTypeId(), 1,
                "Fixture", BUYER));
        var payment = createPayment.createPaymentRequest(new CreatePaymentRequestCommand(BUYER,
                reservation.reservationId(), null, "127.0.0.1"));
        return new Order(payment, reservation.tickets().getFirst().getTicketId());
    }

    private void sendSuccessfulIpn(Order order) {
        Map<String, String> params = new LinkedHashMap<>();
        params.put("vnp_TxnRef", order.ref());
        params.put("vnp_Amount", Long.toString(order.payment().getAmountCents()));
        params.put("vnp_ResponseCode", "00");
        params.put("vnp_TransactionStatus", "00");
        params.put("vnp_TransactionNo", "14000001");
        params.put("vnp_PayDate", "20261128080000");
        params.put("vnp_SecureHash", VN_SIGNER.signQuery(params));
        var path = UriComponentsBuilder.fromPath("/api/payment/vnpay/ipn");
        params.forEach(path::queryParam);
        var response = http.getForEntity(path.toUriString(), JsonNode.class);
        assertThat(response.getStatusCode().value()).isEqualTo(200);
        assertThat(response.getBody().path("RspCode").asText()).isEqualTo("00");
    }

    private String paymentStatus(Order order) {
        return db.queryForObject("SELECT status FROM payment_requests WHERE txn_ref = ?", String.class, order.ref());
    }

    private TicketStatus ticketStatus(Order order) {
        return tickets.getTicket(order.ticketId()).getStatus();
    }

    private boolean cacheVoided(Order order) {
        return Boolean.TRUE.equals(db.queryForObject("SELECT EXISTS (SELECT 1 FROM voided_tickets WHERE ticket_id = ?)",
                Boolean.class, order.ticketId()));
    }

    private static HttpServer startProvider() {
        try {
            var server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
            server.setExecutor(PROVIDER_THREADS);
            server.createContext("/api", exchange -> {
                try (exchange) {
                    var request = JSON.readTree(exchange.getRequestBody());
                    String command = request.path("vnp_Command").asText();
                    String ref = request.path("vnp_TxnRef").asText();
                    boolean query = "querydr".equals(command);
                    Map<String, String> response = new LinkedHashMap<>();
                    response.put("vnp_TxnRef", ref);
                    response.put("vnp_Command", command);
                    response.put("vnp_TmnCode", request.path("vnp_TmnCode").asText());
                    response.put("vnp_Amount", request.path("vnp_Amount").asText());
                    response.put("vnp_TransactionNo", "14000001");
                    response.put("vnp_PayDate", "20261128080000");
                    boolean confirmedRefund = query && SHOW_REFUND_IN_QUERY.containsKey(ref);
                    response.put("vnp_TransactionType", !query || confirmedRefund ? "02" : "01");
                    response.put("vnp_TransactionStatus", "00");
                    boolean slowBody = false;
                    if (query) {
                        QUERY_CALLS.merge(ref, 1, Integer::sum);
                        if (confirmedRefund) {
                            response.put("vnp_ResponseCode", "00");
                            response.put("vnp_Message", "Refund confirmed");
                            response.put("vnp_Amount", "5000000");
                        } else {
                            response.put("vnp_ResponseCode", PAID_AT_PROVIDER.containsKey(ref) ? "00" : "91");
                            response.put("vnp_Message", PAID_AT_PROVIDER.containsKey(ref) ? "Paid" : "Not found yet");
                            response.put("vnp_Amount", "5000000");
                        }
                    } else {
                        int attempt = REFUND_CALLS.merge(ref, 1, Integer::sum);
                        REFUND_REQUEST_IDS.put(ref, request.path("vnp_RequestId").asText());
                        REFUNDED_AT_PROVIDER.put(ref, true);
                        slowBody = LOSE_FIRST_REFUND_ACK.containsKey(ref) && attempt == 1;
                        response.put("vnp_ResponseCode", attempt == 1 ? "00" : "94");
                        response.put("vnp_Message", attempt == 1 ? "Refund finished" : "Refund already submitted");
                    }
                    response.put("vnp_SecureHash", VN_SIGNER.signPipe(response, query ? QUERY_RESPONSE : RESPONSE));
                    byte[] body = JSON.writeValueAsBytes(response);
                    exchange.sendResponseHeaders(200, body.length);
                    if (slowBody) {
                        exchange.getResponseBody().write(body[0]);
                        exchange.getResponseBody().flush();
                        Thread.sleep(17_000);
                        exchange.getResponseBody().write(body, 1, body.length - 1);
                    } else {
                        exchange.getResponseBody().write(body);
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });
            server.start();
            return server;
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    record Order(PaymentRequest payment, UUID ticketId) {
        String ref() { return payment.getTxnRef(); }
    }
}

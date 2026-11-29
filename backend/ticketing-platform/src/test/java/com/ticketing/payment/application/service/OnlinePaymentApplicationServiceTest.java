package com.ticketing.payment.application.service;

import com.ticketing.payment.application.port.OnlinePaymentPort;
import com.ticketing.payment.application.port.OnlinePaymentPort.ProviderCallback;
import com.ticketing.payment.application.port.OnlinePaymentPort.ProviderTransaction;
import com.ticketing.payment.application.port.OnlinePaymentPort.TransactionState;
import com.ticketing.payment.application.port.PaymentRequestRepositoryPort;
import com.ticketing.payment.application.port.ReservationPricingPort;
import com.ticketing.payment.domain.event.PaymentCompletedEvent;
import com.ticketing.payment.domain.event.PaymentFailedEvent;
import com.ticketing.payment.domain.exception.PaymentNotFoundException;
import com.ticketing.payment.domain.model.PaymentRequest;
import com.ticketing.payment.domain.model.PaymentStatus;
import com.ticketing.shared.application.port.OutboxEventPublisherPort;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.transaction.support.TransactionOperations;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OnlinePaymentApplicationServiceTest {
    @Mock
    private PaymentRefundApplicationService refunds;

    @Mock
    private PaymentRequestRepositoryPort repository;
    @Mock
    private OnlinePaymentPort provider;
    @Mock
    private OutboxEventPublisherPort outbox;
    @Mock
    private ReservationPricingPort reservations;

    private OnlinePaymentApplicationService service;

    private static final String BUYER = "buyer@example.com";
    private final UUID reservationId = UUID.randomUUID();
    private PaymentRequest pending;

    @BeforeEach
    void setUp() {
        service = new OnlinePaymentApplicationService(repository, provider, outbox, reservations,
                TransactionOperations.withoutTransaction(), refunds, 90, 120);
        pending = PaymentRequest.builder().paymentRequestId(UUID.randomUUID()).reservationId(reservationId)
                .amountCents(5_000_000L).status(PaymentStatus.PENDING).provider("VNPAY").txnRef("ref1")
                .createdAt(Instant.now()).payExpiresAt(Instant.now().plus(Duration.ofMinutes(10))).build();
    }

    private ProviderCallback cb(long amount, boolean success) {
        return new ProviderCallback("ref1", amount, success, "999", "20260101101010", success ? "00" : "24");
    }

    @Test
    void ipnWithBadSignatureChangesNothing() {
        when(provider.verifyCallback(any())).thenReturn(Optional.empty());
        assertThat(service.handleIpn(Map.of())).containsEntry("RspCode", "97");
        verifyNoInteractions(repository, outbox);
    }

    @Test
    void ipnUnknownOrderIs01() {
        when(provider.verifyCallback(any())).thenReturn(Optional.of(cb(5_000_000L, true)));
        when(repository.findByTxnRef("ref1")).thenReturn(Optional.empty());
        assertThat(service.handleIpn(Map.of())).containsEntry("RspCode", "01");
    }

    @Test
    void ipnWithWrongAmountIsRejectedAndLeavesPaymentPending() {
        when(provider.verifyCallback(any())).thenReturn(Optional.of(cb(1L, true)));
        when(repository.findByTxnRef("ref1")).thenReturn(Optional.of(pending));
        assertThat(service.handleIpn(Map.of())).containsEntry("RspCode", "04");
        assertThat(pending.getStatus()).isEqualTo(PaymentStatus.PENDING);
        verify(outbox, never()).publish(any(), any(), any(), any());
    }

    @Test
    void successfulIpnCompletesPaymentAndPublishesPaymentCompleted() {
        when(provider.verifyCallback(any())).thenReturn(Optional.of(cb(5_000_000L, true)));
        when(repository.findByTxnRef("ref1")).thenReturn(Optional.of(pending));
        when(reservations.isStillHeld(reservationId)).thenReturn(true);
        when(repository.saveIfPending(any())).thenReturn(true);

        assertThat(service.handleIpn(Map.of())).containsEntry("RspCode", "00");

        assertThat(pending.getStatus()).isEqualTo(PaymentStatus.COMPLETED);
        assertThat(pending.getProviderTxnNo()).isEqualTo("999");
        verify(repository).saveIfPending(any());
        verify(outbox).publish(any(), eq("payment-completed"), eq("payment-completed"), any(PaymentCompletedEvent.class));
    }

    @Test
    void failedIpnFailsPaymentAndPublishesPaymentFailed() {
        when(provider.verifyCallback(any())).thenReturn(Optional.of(cb(5_000_000L, false)));
        when(repository.findByTxnRef("ref1")).thenReturn(Optional.of(pending));
        when(repository.saveIfPending(any())).thenReturn(true);

        assertThat(service.handleIpn(Map.of())).containsEntry("RspCode", "00");

        assertThat(pending.getStatus()).isEqualTo(PaymentStatus.FAILED);
        verify(outbox).publish(any(), eq("payment-failed"), eq("payment-failed"), any(PaymentFailedEvent.class));
    }

    @Test
    void duplicateIpnDeliveryIsANoOpAnswered02() {
        pending.setStatus(PaymentStatus.COMPLETED);
        when(provider.verifyCallback(any())).thenReturn(Optional.of(cb(5_000_000L, true)));
        when(repository.findByTxnRef("ref1")).thenReturn(Optional.of(pending));

        assertThat(service.handleIpn(Map.of())).containsEntry("RspCode", "02");
        verify(repository, never()).save(any());
        verify(outbox, never()).publish(any(), any(), any(), any());
    }

    @Test
    void paidButReservationGoneBecomesRefundRequiredWithNoTicketEvent() {
        when(provider.verifyCallback(any())).thenReturn(Optional.of(cb(5_000_000L, true)));
        when(repository.findByTxnRef("ref1")).thenReturn(Optional.of(pending));
        when(reservations.isStillHeld(reservationId)).thenReturn(false);
        when(repository.saveIfPending(any())).thenReturn(true);

        service.handleIpn(Map.of());

        assertThat(pending.getStatus()).isEqualTo(PaymentStatus.REFUND_REQUIRED);
        verify(outbox, never()).publish(any(), any(), any(), any());
    }

    @Test
    void syncSettlesFromProviderQuery() {
        when(repository.findByTxnRef("ref1")).thenReturn(Optional.of(pending));
        when(provider.query(pending)).thenReturn(new ProviderTransaction(TransactionState.SUCCESS, 5_000_000L, "999", "20260101101010", "ok"));
        when(reservations.isStillHeld(reservationId)).thenReturn(true);
        when(repository.saveIfPending(any())).thenReturn(true);

        PaymentRequest result = service.sync("ref1", BUYER);

        verify(reservations).assertOwnedBy(reservationId, BUYER);
        assertThat(result.getStatus()).isEqualTo(PaymentStatus.COMPLETED);
    }

    @Test
    void syncOfSomeoneElsesPaymentIsRefusedBeforeAskingTheProvider() {
        when(repository.findByTxnRef("ref1")).thenReturn(Optional.of(pending));
        org.mockito.Mockito.doThrow(new PaymentNotFoundException("x")).when(reservations).assertOwnedBy(reservationId, "evil@x.com");
        assertThatThrownBy(() -> service.sync("ref1", "evil@x.com")).isInstanceOf(PaymentNotFoundException.class);
        verifyNoInteractions(provider);
    }

    @Test
    void syncKeepsPendingWhenTheProviderIsUnreachable() {
        when(repository.findByTxnRef("ref1")).thenReturn(Optional.of(pending));
        when(provider.query(pending)).thenThrow(new IllegalStateException("timeout"));
        assertThat(service.sync("ref1", BUYER).getStatus()).isEqualTo(PaymentStatus.PENDING);
    }

    @Test
    void syncDoesNotPublishWhenAnotherSettlementAlreadyWon() {
        when(repository.findByTxnRef("ref1")).thenReturn(Optional.of(pending));
        when(provider.query(pending)).thenReturn(new ProviderTransaction(
                TransactionState.SUCCESS, 5_000_000L, "999", "20260101101010", "ok"));
        when(reservations.isStillHeld(reservationId)).thenReturn(true);
        when(repository.saveIfPending(any())).thenReturn(false);

        assertThat(service.sync("ref1", BUYER).getStatus()).isEqualTo(PaymentStatus.PENDING);
        verify(outbox, never()).publish(any(), any(), any(), any());
    }

    @Test
    void syncDoesNotReturnSuccessWhenSettlementPersistenceFails() {
        when(repository.findByTxnRef("ref1")).thenReturn(Optional.of(pending));
        when(provider.query(pending)).thenReturn(new ProviderTransaction(
                TransactionState.SUCCESS, 5_000_000L, "999", "20260101101010", "ok"));
        when(reservations.isStillHeld(reservationId)).thenReturn(true);
        when(repository.saveIfPending(any())).thenThrow(new DataAccessResourceFailureException("database unavailable"));

        assertThatThrownBy(() -> service.sync("ref1", BUYER))
                .isInstanceOf(DataAccessResourceFailureException.class);
        verify(outbox, never()).publish(any(), any(), any(), any());
    }

    @Test
    void syncPropagatesOutboxFailureAfterSettlement() {
        when(repository.findByTxnRef("ref1")).thenReturn(Optional.of(pending));
        when(provider.query(pending)).thenReturn(new ProviderTransaction(
                TransactionState.SUCCESS, 5_000_000L, "999", "20260101101010", "ok"));
        when(reservations.isStillHeld(reservationId)).thenReturn(true);
        when(repository.saveIfPending(any())).thenReturn(true);
        doThrow(new IllegalStateException("outbox unavailable")).when(outbox).publish(any(),
                eq("payment-completed"), eq("payment-completed"), any(PaymentCompletedEvent.class));

        assertThatThrownBy(() -> service.sync("ref1", BUYER))
                .isInstanceOf(IllegalStateException.class).hasMessageContaining("outbox unavailable");
    }

    @Test
    void syncDoesNotFailAPaymentThatIsMerelyStillOpen() {
        when(repository.findByTxnRef("ref1")).thenReturn(Optional.of(pending));
        when(provider.query(pending)).thenReturn(new ProviderTransaction(TransactionState.NOT_FOUND, 0, null, null, "none"));
        assertThat(service.sync("ref1", BUYER).getStatus()).isEqualTo(PaymentStatus.PENDING); // buyer may still be paying
    }

    @Test
    void reconcileFailsAPaymentPastItsDeadlineThatTheProviderNeverSaw() {
        pending.setPayExpiresAt(Instant.now().minus(Duration.ofMinutes(10)));
        pending.setCreatedAt(Instant.now().minus(Duration.ofMinutes(20)));
        when(repository.latestPaymentId()).thenReturn(1L);
        when(repository.findPendingPayments(any(), any(), eq(0L), eq(1L), eq(20))).thenReturn(List.of(pending));
        when(provider.query(pending)).thenReturn(new ProviderTransaction(TransactionState.NOT_FOUND, 0, null, null, "none"));
        when(repository.saveIfPending(any())).thenReturn(true);

        service.reconcile();

        assertThat(pending.getStatus()).isEqualTo(PaymentStatus.FAILED);
        verify(outbox).publish(any(), eq("payment-failed"), eq("payment-failed"), any(PaymentFailedEvent.class));
    }

    @Test
    void reconcileLeavesFreshPaymentsAlone() {
        service.reconcile();
        verifyNoInteractions(provider);
    }

    @Test
    void syncFindsConfirmedLateChargeForATimedOutPayment() {
        pending.setStatus(PaymentStatus.FAILED);
        pending.setFailureReason("payment window expired");
        pending.setCompletedAt(Instant.now().minusSeconds(30));
        when(repository.findByTxnRef("ref1")).thenReturn(Optional.of(pending));
        when(provider.query(pending)).thenReturn(new ProviderTransaction(TransactionState.SUCCESS,
                pending.getAmountCents(), "999", "20260101101010", "ok"));
        when(repository.saveIfFailed(any())).thenReturn(true);

        assertThat(service.sync("ref1", BUYER).getStatus()).isEqualTo(PaymentStatus.REFUND_REQUIRED);
        verifyNoInteractions(outbox);
    }

    @Test
    void syncDoesNotReopenAnOldExpiredPayment() {
        pending.setStatus(PaymentStatus.FAILED);
        pending.setFailureReason("payment window expired");
        pending.setCompletedAt(Instant.now().minus(Duration.ofHours(2)));
        when(repository.findByTxnRef("ref1")).thenReturn(Optional.of(pending));

        assertThat(service.sync("ref1", BUYER).getStatus()).isEqualTo(PaymentStatus.FAILED);
        verifyNoInteractions(provider);
    }
}

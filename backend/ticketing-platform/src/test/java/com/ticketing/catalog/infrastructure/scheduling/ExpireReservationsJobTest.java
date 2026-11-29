package com.ticketing.catalog.infrastructure.scheduling;

import com.ticketing.catalog.application.port.CancelReservationCommand;
import com.ticketing.catalog.application.port.CancelReservationUseCase;
import com.ticketing.catalog.application.port.ConfirmReservationUseCase;
import com.ticketing.catalog.application.port.RefundReservationUseCase;
import com.ticketing.catalog.application.port.ReservationPaymentGuardPort;
import com.ticketing.catalog.application.port.TicketRepositoryPort;
import com.ticketing.catalog.domain.model.Ticket;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ExpireReservationsJobTest {

    @Mock
    private TicketRepositoryPort tickets;
    @Mock
    private CancelReservationUseCase cancel;
    @Mock
    private ReservationPaymentGuardPort payments;
    @Mock
    private ConfirmReservationUseCase confirm;
    @Mock
    private RefundReservationUseCase refund;
    @Test
    void delegatesEachExpiredReservationOnceForALockedCancellationCheck() {
        UUID abandoned = UUID.randomUUID();
        UUID paying = UUID.randomUUID();
        when(tickets.findExpiredReservations(any(Instant.class))).thenReturn(List.of(
                Ticket.builder().reservationId(abandoned).build(), Ticket.builder().reservationId(paying).build(),
                Ticket.builder().reservationId(paying).build()));

        new ExpireReservationsJob(tickets, cancel, payments, confirm, refund).expireStaleReservations();

        verify(cancel).cancelReservation(new CancelReservationCommand(abandoned, "reservation expired"));
        verify(cancel, times(1)).cancelReservation(new CancelReservationCommand(paying, "reservation expired"));
    }
}

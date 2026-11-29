package com.ticketing.notification.infrastructure.persistence;

import com.ticketing.notification.application.port.TicketEmailDeliveryPort;
import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import java.util.UUID;

@Component
@RequiredArgsConstructor
public class TicketEmailDeliveryAdapter implements TicketEmailDeliveryPort {
    private final JdbcTemplate jdbc;

    @Override
    @Transactional(propagation = Propagation.MANDATORY)
    public boolean claim(UUID eventId) {
        return jdbc.update("""
                INSERT INTO ticket_email_deliveries (event_id) VALUES (?)
                ON CONFLICT DO NOTHING
                """, eventId) == 1;
    }
}

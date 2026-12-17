package com.ticketing.notification.infrastructure.persistence;

import com.ticketing.notification.application.port.AccountEmailDeliveryPort;
import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Component
@RequiredArgsConstructor
public class AccountEmailDeliveryAdapter implements AccountEmailDeliveryPort {
    private final JdbcTemplate jdbc;

    @Override
    @Transactional(propagation = Propagation.MANDATORY)
    public boolean claim(String eventId) {
        return jdbc.update("""
                INSERT INTO account_email_deliveries (event_id) VALUES (?)
                ON CONFLICT DO NOTHING
                """, eventId) == 1;
    }
}

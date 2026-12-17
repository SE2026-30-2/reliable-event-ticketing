package com.ticketing.notification.infrastructure.messaging;

import com.ticketing.notification.application.port.SendUserNotificationUseCase;
import com.ticketing.notification.domain.event.EmailVerificationRequestedEvent;
import com.ticketing.notification.domain.event.PasswordResetRequestedEvent;
import lombok.RequiredArgsConstructor;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
@RequiredArgsConstructor
public class UserEventListener {

    private final SendUserNotificationUseCase sendUserNotificationUseCase;

    @KafkaListener(topics = "${kafka.topic.email-verification-requested}", groupId = "ticketing-platform-notification")
    public void onEmailVerificationRequested(EmailVerificationRequestedEvent event) {
        sendUserNotificationUseCase.handleEmailVerificationRequested(event);
    }

    @KafkaListener(topics = "${kafka.topic.password-reset-requested}", groupId = "ticketing-platform-notification")
    public void onPasswordResetRequested(PasswordResetRequestedEvent event) {
        sendUserNotificationUseCase.handlePasswordResetRequested(event);
    }
}

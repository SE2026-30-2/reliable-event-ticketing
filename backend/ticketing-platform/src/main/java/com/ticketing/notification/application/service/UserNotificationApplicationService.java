package com.ticketing.notification.application.service;

import com.ticketing.notification.application.port.AccountEmailDeliveryPort;
import com.ticketing.notification.application.port.EmailSenderPort;
import com.ticketing.notification.application.port.SendUserNotificationUseCase;
import com.ticketing.notification.domain.event.EmailVerificationRequestedEvent;
import com.ticketing.notification.domain.event.PasswordResetRequestedEvent;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

@Service
@RequiredArgsConstructor
@Slf4j
public class UserNotificationApplicationService implements SendUserNotificationUseCase {

    private final EmailSenderPort emailSenderPort;
    private final AccountEmailDeliveryPort accountEmailDelivery;

    @Value("${notification.mail.verification.subject}")
    private String verificationSubject;

    @Value("${notification.mail.verification.body-template}")
    private String verificationBodyTemplate;

    @Value("${notification.mail.verification.link-template}")
    private String verificationLinkTemplate;

    @Value("${notification.mail.password-reset.subject}")
    private String passwordResetSubject;

    @Value("${notification.mail.password-reset.body-template}")
    private String passwordResetBodyTemplate;

    @Value("${notification.mail.password-reset.link-template}")
    private String passwordResetLinkTemplate;

    @Override
    @Transactional
    public void handleEmailVerificationRequested(EmailVerificationRequestedEvent event) {
        if (event == null || !StringUtils.hasText(event.getEmail()) || !StringUtils.hasText(event.getToken())) {
            throw new IllegalArgumentException("Email verification notification requires a recipient and token");
        }
        if (StringUtils.hasText(event.getEventId()) && !accountEmailDelivery.claim(event.getEventId())) {
            return;
        }

        String link = String.format(verificationLinkTemplate, event.getToken());
        String body = String.format(verificationBodyTemplate, nameOrFallback(event.getFullName()), link);

        emailSenderPort.send(event.getEmail(), verificationSubject, body);
        log.info("Email verification link sent. eventId={}", event.getEventId());
    }

    @Override
    @Transactional
    public void handlePasswordResetRequested(PasswordResetRequestedEvent event) {
        if (event == null || !StringUtils.hasText(event.getEmail()) || !StringUtils.hasText(event.getToken())) {
            throw new IllegalArgumentException("Password reset notification requires a recipient and token");
        }
        if (StringUtils.hasText(event.getEventId()) && !accountEmailDelivery.claim(event.getEventId())) {
            return;
        }

        String link = String.format(passwordResetLinkTemplate, event.getToken());
        String body = String.format(passwordResetBodyTemplate, nameOrFallback(event.getFullName()), link);

        emailSenderPort.send(event.getEmail(), passwordResetSubject, body);
        log.info("Password reset link sent. eventId={}", event.getEventId());
    }

    private static String nameOrFallback(String fullName) {
        return StringUtils.hasText(fullName) ? fullName : "there";
    }
}

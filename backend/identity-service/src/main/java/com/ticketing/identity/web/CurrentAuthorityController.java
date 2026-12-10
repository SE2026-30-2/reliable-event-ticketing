package com.ticketing.identity.web;

import com.ticketing.identity.application.port.UserRepositoryPort;
import com.ticketing.identity.domain.model.User;
import com.ticketing.identity.domain.model.UserStatus;
import com.ticketing.identity.web.dto.CurrentAuthorityResponse;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Comparator;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import lombok.RequiredArgsConstructor;

/** Private, read-only authority projection for the Ticketing service. */
@RestController
@RequiredArgsConstructor
public class CurrentAuthorityController {

    private static final String SERVICE_CREDENTIAL_HEADER = "X-Ticketing-Service-Credential";

    private final UserRepositoryPort userRepository;

    @Value("${security.internal.authority.shared-secret:}")
    private String configuredServiceCredential;

    @PostMapping("/internal/v1/authority/check")
    public CurrentAuthorityResponse check(
            @org.springframework.security.core.annotation.AuthenticationPrincipal Jwt userJwt,
            @RequestHeader(value = SERVICE_CREDENTIAL_HEADER, required = false) String serviceCredential) {
        if (!validServiceCredential(serviceCredential)) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Invalid service credential");
        }
        if (userJwt == null || userJwt.getSubject() == null || userJwt.getSubject().isBlank()) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "A valid user JWT is required");
        }

        User user = userRepository.findByEmail(userJwt.getSubject().trim())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.FORBIDDEN, "Account is unavailable"));
        if (user.getStatus() != UserStatus.ACTIVE) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Account is unavailable");
        }

        return new CurrentAuthorityResponse(
                user.getStatus(),
                user.getRoles().stream().sorted(Comparator.naturalOrder()).toList(),
                user.isEmailVerified());
    }

    private boolean validServiceCredential(String supplied) {
        if (configuredServiceCredential == null || configuredServiceCredential.length() < 32
                || supplied == null || supplied.isBlank()) {
            return false;
        }
        return MessageDigest.isEqual(
                configuredServiceCredential.getBytes(StandardCharsets.UTF_8),
                supplied.getBytes(StandardCharsets.UTF_8));
    }
}

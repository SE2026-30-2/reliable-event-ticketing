package com.ticketing.identity.application.service;

import com.ticketing.identity.application.port.UserRepositoryPort;
import com.ticketing.identity.application.port.RefreshTokenRepositoryPort;
import com.ticketing.identity.domain.model.User;
import com.ticketing.identity.domain.model.UserStatus;

import java.time.Instant;
import java.sql.Timestamp;
import java.util.UUID;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import lombok.extern.slf4j.Slf4j;

/**
 * Persists a failed-login attempt in its OWN transaction ({@code REQUIRES_NEW}), committed before
 * control returns to the caller. This is deliberately split out of
 * {@link UserApplicationService#login}: that method is itself {@code @Transactional}, and it
 * throws {@code InvalidCredentialsException} right after recording the failure - left inline, the
 * default rollback-on-RuntimeException behavior would roll back the whole method's transaction,
 * silently discarding the very attempt-count increment the exception was meant to leave behind.
 * {@code REQUIRES_NEW} only takes effect through Spring's proxy, which is why this has to be a
 * separate bean rather than a private/self-invoked method on {@code UserApplicationService}.
 */
@Service
@Slf4j
public class AccountLockoutRecorder {

    private final UserRepositoryPort userRepositoryPort;
    private final RefreshTokenRepositoryPort refreshTokenRepositoryPort;

    private final JdbcTemplate jdbcTemplate;

    public AccountLockoutRecorder(UserRepositoryPort userRepositoryPort) {
        this(userRepositoryPort, null, null);
    }

    public AccountLockoutRecorder(UserRepositoryPort userRepositoryPort,
                                  RefreshTokenRepositoryPort refreshTokenRepositoryPort) {
        this(userRepositoryPort, refreshTokenRepositoryPort, null);
    }

    public AccountLockoutRecorder(UserRepositoryPort userRepositoryPort, JdbcTemplate jdbcTemplate) {
        this(userRepositoryPort, null, jdbcTemplate);
    }

    @Autowired
    public AccountLockoutRecorder(UserRepositoryPort userRepositoryPort,
                                  RefreshTokenRepositoryPort refreshTokenRepositoryPort,
                                  JdbcTemplate jdbcTemplate) {
        this.userRepositoryPort = userRepositoryPort;
        this.refreshTokenRepositoryPort = refreshTokenRepositoryPort;
        this.jdbcTemplate = jdbcTemplate;
    }

    /**
     * With Open-Session-In-View the REQUIRES_NEW transaction below reuses the request's EntityManager when the caller
     * is not itself transactional (login deliberately is not). It would then read the user as it was loaded at the
     * start of the request and lose concurrent failure counts, so the persistence context is cleared once the
     * advisory lock is held. Null in plain unit tests.
     */
    @jakarta.persistence.PersistenceContext
    private jakarta.persistence.EntityManager entityManager;

    @Value("${security.account.max-failed-login-attempts}")
    private int maxFailedLoginAttempts;

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordFailedAttempt(UUID userId) {
        recordFailedAttemptResult(userId);
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public FailureOutcome recordFailedAttemptResult(UUID userId) {
        if (jdbcTemplate != null) {
            jdbcTemplate.execute("SELECT pg_advisory_xact_lock(610265020)");
        }
        if (entityManager != null) {
            entityManager.clear();   // read the committed state that earlier (now finished) failures left behind
        }
        FailureOutcome[] outcome = {FailureOutcome.RECORDED};
        userRepositoryPort.findById(userId).ifPresent(user -> {
            if (user.getStatus() == UserStatus.LOCKED) {
                // Lost the race to an earlier failure that already locked the account: report it, but do not
                // count, revoke or log the lockout a second time.
                outcome[0] = FailureOutcome.LOCKED;
                return;
            }
            int attempts = user.getFailedLoginAttempts() + 1;
            user.setFailedLoginAttempts(attempts);
            if (attempts >= maxFailedLoginAttempts) {
                boolean finalAdmin = user.getRoles().contains("ADMIN")
                        && isOnlyActiveAdmin(user.getId());
                if (finalAdmin) {
                    Instant until = Instant.now().plusSeconds(15 * 60);
                    user.setPasswordThrottleUntil(until);
                    outcome[0] = FailureOutcome.FINAL_ADMIN_THROTTLED;
                    appendSecurityEvent("FINAL_ADMIN_PASSWORD_THROTTLE", user);
                    log.warn("Final ACTIVE ADMIN {} received fixed 15-minute password throttle", user.getEmail());
                } else {
                    user.setStatus(UserStatus.LOCKED);
                    outcome[0] = FailureOutcome.LOCKED;
                    if (refreshTokenRepositoryPort != null) {
                        refreshTokenRepositoryPort.revokeAllForUser(user.getId());
                    }
                    appendSecurityEvent("ACCOUNT_LOCKOUT", user);
                    log.warn("User {} locked after {} consecutive failed login attempts", user.getEmail(), attempts);
                }
            }
            user.setUpdatedAt(Instant.now());
            userRepositoryPort.save(user);
        });
        return outcome[0];
    }

    public boolean hasActiveThrottle(User user, Instant now) {
        return user.getPasswordThrottleUntil() != null
                && user.getPasswordThrottleUntil().isAfter(now);
    }

    public long retryAfterSeconds(User user, Instant now) {
        if (user.getPasswordThrottleUntil() == null) {
            return 0;
        }
        long seconds = java.time.Duration.between(now, user.getPasswordThrottleUntil()).getSeconds();
        return Math.max(1, seconds);
    }

    private boolean isOnlyActiveAdmin(UUID userId) {
        if (jdbcTemplate == null) {
            return false;
        }
        Integer count = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM users u JOIN user_roles r ON r.user_id = u.id " +
                "WHERE u.status = 'ACTIVE' AND r.role = 'ADMIN'",
                Integer.class);
        return count != null && count == 1
                && Boolean.TRUE.equals(jdbcTemplate.queryForObject(
                        "SELECT EXISTS(SELECT 1 FROM users u JOIN user_roles r ON r.user_id = u.id " +
                        "WHERE u.id = ? AND u.status = 'ACTIVE' AND r.role = 'ADMIN')",
                        Boolean.class, userId));
    }

    private void appendSecurityEvent(String eventType, User user) {
        if (jdbcTemplate != null) {
            jdbcTemplate.update(
                    "INSERT INTO security_event " +
                    "(event_type, subject_email, actor_user_id, detail, created_at) " +
                    "VALUES (?, ?, ?, ?, ?)",
                    eventType, user.getEmail(), user.getId(),
                    "Automatic failed-password policy", Timestamp.from(Instant.now()));
        }
    }

    public enum FailureOutcome {
        RECORDED,
        LOCKED,
        FINAL_ADMIN_THROTTLED
    }
}

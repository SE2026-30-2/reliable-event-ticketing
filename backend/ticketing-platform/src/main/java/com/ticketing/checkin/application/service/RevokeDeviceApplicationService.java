package com.ticketing.checkin.application.service;

import com.ticketing.checkin.application.port.DeviceRepositoryPort;
import com.ticketing.checkin.application.port.RevokeDeviceCommand;
import com.ticketing.checkin.application.port.RevokeDeviceUseCase;
import com.ticketing.checkin.domain.exception.DeviceNotFoundException;
import com.ticketing.checkin.domain.model.CheckinDevice;
import com.ticketing.checkin.domain.model.DeviceStatus;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;

/**
 * Revoking a device is immediate and permanent in this system - there is no "reactivate," a lost
 * or compromised scanner gets a brand new device+key registered instead. Every subsequent
 * submission from the old key (including anything already queued offline on that device) is
 * rejected as {@code DEVICE_REVOKED} and logged, not silently dropped.
 */
@Service
@RequiredArgsConstructor
@Slf4j
@Transactional
public class RevokeDeviceApplicationService implements RevokeDeviceUseCase {

    private final DeviceRepositoryPort deviceRepositoryPort;

    private final java.time.Clock clock;

    @Override
    public CheckinDevice revokeDevice(RevokeDeviceCommand command) {
        DeviceRepositoryPort.RevocationOutcome outcome = deviceRepositoryPort.revoke(command.deviceId(), clock.instant());
        CheckinDevice device = outcome.device();
        // Structured audit (no durable actor column exists; a revoked_by column needs separate approval - BATCH-07 open issue).
        log.info("AUDIT device.revoke device={} actor={} previous={} result={} transitioned={} revokedAt={}", device.getDeviceId(),
                command.actor(), outcome.transitioned() ? "ACTIVE" : "REVOKED", device.getStatus(), outcome.transitioned(), device.getRevokedAt());
        return device;
    }
}

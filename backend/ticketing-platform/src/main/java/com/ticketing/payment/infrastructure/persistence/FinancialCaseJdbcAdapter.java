package com.ticketing.payment.infrastructure.persistence;

import com.ticketing.payment.application.port.FinancialCasePort;
import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Component;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

@Component
@RequiredArgsConstructor
public class FinancialCaseJdbcAdapter implements FinancialCasePort {

    private static final String COLS = "case_id, payment_request_id, reservation_id, case_type, severity, state, provider_environment, "
            + "opened_at, ack_due_at, action_due_at, acknowledged_at, acknowledged_by, closed_at, close_reason, summary, "
            + "(state <> 'CLOSED' AND (action_due_at < now() OR (state = 'OPEN' AND ack_due_at < now()))) AS overdue";

    private static final RowMapper<FinancialCase> CASE = (rs, i) -> new FinancialCase(rs.getObject(1, UUID.class),
            rs.getObject(2, UUID.class), rs.getObject(3, UUID.class), rs.getString(4), rs.getString(5), rs.getString(6),
            rs.getString(7), inst(rs.getTimestamp(8)), inst(rs.getTimestamp(9)), inst(rs.getTimestamp(10)),
            inst(rs.getTimestamp(11)), rs.getString(12), inst(rs.getTimestamp(13)), rs.getString(14), rs.getString(15),
            rs.getBoolean(16));

    private final JdbcTemplate jdbc;

    private static Instant inst(Timestamp t) {
        return t == null ? null : t.toInstant();
    }

    @Override
    public boolean open(CaseDraft d) {
        // One statement: the dedup index arbitrates concurrent detectors, and the SYSTEM_OPENED disposition exists iff the case does.
        return jdbc.update("""
                WITH ins AS (
                  INSERT INTO payment_financial_cases(payment_request_id, reservation_id, case_type, dedup_key, severity,
                      provider_environment, ack_due_at, action_due_at, summary)
                  VALUES (?,?,?,?,?,?, now() + interval '24 hours', now() + interval '48 hours', ?)
                  ON CONFLICT (payment_request_id, case_type, dedup_key) WHERE state <> 'CLOSED' DO NOTHING
                  RETURNING case_id)
                INSERT INTO payment_dispositions(case_id, action, actor, actor_role, reason, previous_state, new_state)
                SELECT case_id, 'SYSTEM_OPENED', 'system', 'SYSTEM', ?, 'OPEN', 'OPEN' FROM ins
                """, d.paymentRequestId(), d.reservationId(), d.caseType(), d.dedupKey() == null ? "-" : d.dedupKey(), d.severity(),
                d.providerEnvironment() == null ? "UNKNOWN_LEGACY" : d.providerEnvironment(), cut(d.summary(), 500),
                cut(d.summary(), 1000)) == 1;
    }

    @Override
    public int closeOpen(UUID paymentRequestId, Collection<String> caseTypes, String closeReason) {
        if (caseTypes.isEmpty()) {
            return 0;
        }
        String in = String.join(",", caseTypes.stream().map(t -> "?").toList());
        List<Object> args = new ArrayList<>();
        args.add(paymentRequestId);
        args.addAll(caseTypes);
        args.add(closeReason);
        // The audit row must carry the state the case really had (OPEN, ACKNOWLEDGED or ACTION_RECORDED), so it is read under the row lock
        // in the same statement that closes the case.
        List<Object[]> closed = jdbc.query("WITH old AS (SELECT case_id, state AS prev FROM payment_financial_cases "
                + "WHERE payment_request_id=? AND state <> 'CLOSED' AND case_type IN (" + in + ") FOR UPDATE) "
                + "UPDATE payment_financial_cases c SET state='CLOSED', closed_at=now(), close_reason=? FROM old WHERE c.case_id = old.case_id "
                + "RETURNING c.case_id, old.prev",
                (rs, i) -> new Object[]{rs.getObject(1, UUID.class), rs.getString(2)}, args.toArray());
        for (Object[] row : closed) {
            jdbc.update("INSERT INTO payment_dispositions(case_id, action, actor, actor_role, reason, previous_state, new_state) "
                    + "VALUES (?, 'SYSTEM_CLOSED', 'system', 'SYSTEM', ?, ?, 'CLOSED')", row[0], closeReason, row[1]);
        }
        return closed.size();
    }

    private static String where(String state, String type, String severity, boolean overdueOnly, List<Object> args) {
        StringBuilder w = new StringBuilder(" WHERE 1=1");
        if (state != null && !state.isBlank()) {
            w.append(" AND state = ?");
            args.add(state);
        }
        if (type != null && !type.isBlank()) {
            w.append(" AND case_type = ?");
            args.add(type);
        }
        if (severity != null && !severity.isBlank()) {
            w.append(" AND severity = ?");
            args.add(severity);
        }
        if (overdueOnly) {
            w.append(" AND state <> 'CLOSED' AND (action_due_at < now() OR (state = 'OPEN' AND ack_due_at < now()))");
        }
        return w.toString();
    }

    @Override
    public List<FinancialCase> list(String state, String caseType, String severity, boolean overdueOnly, int page, int size) {
        List<Object> args = new ArrayList<>();
        String w = where(state, caseType, severity, overdueOnly, args);
        args.add(size);
        args.add((long) page * size);
        return jdbc.query("SELECT " + COLS + " FROM payment_financial_cases" + w
                + " ORDER BY (state = 'CLOSED'), (severity = 'HIGH') DESC, ack_due_at, case_id LIMIT ? OFFSET ?", CASE, args.toArray());
    }

    @Override
    public long count(String state, String caseType, String severity, boolean overdueOnly) {
        List<Object> args = new ArrayList<>();
        String w = where(state, caseType, severity, overdueOnly, args);
        Long n = jdbc.queryForObject("SELECT count(*) FROM payment_financial_cases" + w, Long.class, args.toArray());
        return n == null ? 0 : n;
    }

    @Override
    public Optional<FinancialCase> find(UUID caseId) {
        return jdbc.query("SELECT " + COLS + " FROM payment_financial_cases WHERE case_id = ?", CASE, caseId).stream().findFirst();
    }

    @Override
    public List<FinancialCase> findForPayment(UUID paymentRequestId) {
        return jdbc.query("SELECT " + COLS + " FROM payment_financial_cases WHERE payment_request_id = ? ORDER BY opened_at, case_id",
                CASE, paymentRequestId);
    }

    @Override
    public List<Disposition> dispositions(UUID caseId) {
        return jdbc.query("SELECT disposition_id, case_id, action, actor, actor_role, occurred_at, reason, evidence_type, "
                + "evidence_reference, previous_state, new_state FROM payment_dispositions WHERE case_id = ? ORDER BY disposition_id",
                (rs, i) -> new Disposition(rs.getLong(1), rs.getObject(2, UUID.class), rs.getString(3), rs.getString(4), rs.getString(5),
                        inst(rs.getTimestamp(6)), rs.getString(7), rs.getString(8), rs.getString(9), rs.getString(10), rs.getString(11)),
                caseId);
    }

    @Override
    public boolean acknowledge(UUID caseId, String actor, String reason) {
        int n = jdbc.update("UPDATE payment_financial_cases SET state='ACKNOWLEDGED', acknowledged_at=now(), acknowledged_by=? "
                + "WHERE case_id=? AND state='OPEN'", actor, caseId);
        if (n == 1) {
            jdbc.update("INSERT INTO payment_dispositions(case_id, action, actor, actor_role, reason, previous_state, new_state) "
                    + "VALUES (?, 'ACKNOWLEDGE', ?, 'ADMIN', ?, 'OPEN', 'ACKNOWLEDGED')", caseId, actor, cut(reason, 1000));
        }
        return n == 1;
    }

    @Override
    public boolean disposition(UUID caseId, String action, String newState, String closeReason, String actor, String reason,
                               String evidenceType, String evidenceReference) {
        String previous = jdbc.query("SELECT state FROM payment_financial_cases WHERE case_id=? FOR UPDATE", (rs, i) -> rs.getString(1), caseId)
                .stream().findFirst().orElse(null);
        if (previous == null || "CLOSED".equals(previous)) {
            return false;
        }
        if ("CLOSED".equals(newState)) {
            jdbc.update("UPDATE payment_financial_cases SET state='CLOSED', closed_at=now(), close_reason=? WHERE case_id=?", closeReason, caseId);
        } else {
            jdbc.update("UPDATE payment_financial_cases SET state=? WHERE case_id=?", newState, caseId);
        }
        jdbc.update("INSERT INTO payment_dispositions(case_id, action, actor, actor_role, reason, evidence_type, evidence_reference, "
                + "previous_state, new_state) VALUES (?,?,?, 'ADMIN', ?,?,?,?,?)", caseId, action, actor, cut(reason, 1000),
                evidenceType, cut(evidenceReference, 500), previous, newState);
        return true;
    }

    private static String cut(String s, int max) {
        return s == null ? null : s.length() <= max ? s : s.substring(0, max);
    }
}

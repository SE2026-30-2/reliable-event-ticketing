"""BATCH-08 PoC-10 (scratch, NOT production): refund claim / transfer / manual void versus offline designation+snapshot.
Runs on a throw-away postgres:16-alpine container (random loopback port, no volume, removed at the end). Models the proposed
lock protocol on a minimal schema using the SAME advisory-lock function and namespace as production (pg_advisory_xact_lock[_shared](0x0B030001, key)).
It verifies the lock protocol at PostgreSQL level. It does NOT execute production code (PaymentRefundApplicationService etc.).
Ordering is controlled by pg_locks observation (blocked sessions), never by sleeping."""
import json, os, queue, subprocess, sys, threading, time, uuid, datetime

NS = 0x0B030001
KEY = 4242
IMAGE = 'postgres:16-alpine'
name = 'b08-poc-pg-' + uuid.uuid4().hex[:8]
OUT = os.path.join(os.path.dirname(__file__), 'pg-poc-evidence.json')
results = []

def sh(*a, check=True):
    p = subprocess.run(a, capture_output=True, text=True)
    if check and p.returncode: raise RuntimeError(p.stderr)
    return p.stdout

class Sess:
    def __init__(self, label):
        self.label = label; self.q = queue.Queue()
        self.p = subprocess.Popen(['docker', 'exec', '-i', name, 'psql', '-X', '-q', '-t', '-A', '-U', 'postgres', '-d', 'poc', '-v', 'ON_ERROR_STOP=0'],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        threading.Thread(target=self._read, daemon=True).start()
        self.send("SET lock_timeout='20s'; SET application_name='%s';" % label); self.wait()
    def _read(self):
        for line in self.p.stdout: self.q.put(line.rstrip('\n'))
    def send(self, sql):
        self.p.stdin.write(sql + "\n\\echo __DONE__\n"); self.p.stdin.flush()
    def wait(self, timeout=30):
        out = []; end = time.time() + timeout
        while time.time() < end:
            try: l = self.q.get(timeout=0.2)
            except queue.Empty: continue
            if l == '__DONE__': return out
            out.append(l)
        raise TimeoutError(self.label + ' timeout; got ' + repr(out))
    def run(self, sql): self.send(sql); return self.wait()
    def close(self):
        try: self.p.stdin.write('\\q\n'); self.p.stdin.flush()
        except Exception: pass

mon = None
def blocked(label):
    r = mon.run("SELECT count(*) FROM pg_stat_activity WHERE application_name='%s' AND wait_event_type='Lock';" % label)
    return int(r[0]) > 0
def wait_blocked(label, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        if blocked(label): return True
        time.sleep(0.02)  # polling interval only; ordering is established by the observed lock wait
    raise TimeoutError('%s never blocked' % label)

def reset(devices=False, mode='shared'):
    mon.run("TRUNCATE tickets, holds, devices, snapshots, config; INSERT INTO tickets VALUES (1,'ISSUED'),(2,'ISSUED'),(3,'ISSUED'); INSERT INTO config VALUES ('%s');" % mode)
    if devices: mon.run("INSERT INTO devices VALUES (1);")

GATE_S = "SELECT pg_advisory_xact_lock_shared(%d,%d);" % (NS, KEY)
GATE_X = "SELECT pg_advisory_xact_lock(%d,%d);" % (NS, KEY)
# Operations (the three protected mutators + the cancellation exception). 'use_gate' toggles the proposed protocol vs current code.
def op_check(s):  return int(s.run("SELECT count(*) FROM devices;")[0])      # D-15 usageEstablishable analogue: any device row for the event
def op_apply(s, op, t=1):
    if op == 'refund': s.run("INSERT INTO holds VALUES (%d,'REFUND');" % t)
    elif op == 'transfer': s.run("UPDATE tickets SET status='TRANSFERRED' WHERE ticket_id=%d;" % t)
    elif op == 'void': s.run("UPDATE tickets SET status='VOID' WHERE ticket_id=%d;" % t)
def designate_body(s, use_gate=True):
    s.run("BEGIN;" )
    if use_gate:
        if s.run("SELECT mode FROM config;")[0] == 'off':
            s.run("ROLLBACK;"); return 'REFUSED_GATE_OFF'
        s.run(GATE_X + " SELECT 1 FROM events WHERE event_id=1 FOR UPDATE;")
    return 'OK'
def designate_finish(s):
    s.run("INSERT INTO snapshots SELECT 1, ticket_id FROM tickets t WHERE status='ISSUED' AND NOT EXISTS (SELECT 1 FROM holds h WHERE h.ticket_id=t.ticket_id); INSERT INTO devices VALUES (1);")
def invariant():
    bad = mon.run("SELECT count(*) FROM snapshots s JOIN tickets t USING(ticket_id) WHERE t.status<>'ISSUED' OR EXISTS (SELECT 1 FROM holds h WHERE h.ticket_id=s.ticket_id);")
    return int(bad[0]) == 0
def state():
    return {'snapshot': mon.run("SELECT coalesce(string_agg(ticket_id::text,','),'') FROM snapshots;")[0], 'holds': mon.run("SELECT coalesce(string_agg(ticket_id::text,','),'') FROM holds;")[0],
            'tickets': mon.run("SELECT string_agg(ticket_id||':'||status, ',' ORDER BY ticket_id) FROM tickets;")[0], 'device': int(mon.run("SELECT count(*) FROM devices;")[0])}

def scenario(name_, fn):
    t0 = time.time()
    try:
        info = fn(); res = {'scenario': name_, 'result': 'PASS', **info}
    except Exception as e:
        res = {'scenario': name_, 'result': 'FAIL', 'error': repr(e)}
    res['seconds'] = round(time.time() - t0, 2); results.append(res); print(res['result'], name_, {k: v for k, v in res.items() if k not in ('scenario', 'result')}); sys.stdout.flush()

def make_pair(op, order, rollback=None):
    GS = GATE_S + " SELECT 1 FROM events WHERE event_id=1 FOR SHARE;"      # mutator side: G shared then L1 FOR SHARE (existing lockShared order)
    def run():
        reset(); C, D = Sess('C'), Sess('D'); info = {'op': op, 'order': order, 'rollback': rollback}
        try:
            if order == 'D_first':
                designate_body(D)                                          # D holds G exclusive + L1
                C.send("BEGIN;" + GS + " SELECT count(*) FROM devices;")   # C starts after D and must wait for the gate
                info['C_blocked_on_D'] = wait_blocked('C')
                designate_finish(D)
                D.run("ROLLBACK;" if rollback == 'D' else "COMMIT;")
                out = [x for x in C.wait() if x.strip()]
                if int(out[-1]):                                           # D-15: a device row for the event closes the voluntary path
                    C.run("ROLLBACK;"); info['C_outcome'] = 'REFUSED_DEVICE_EXISTS'
                else:
                    op_apply(C, op); C.run("COMMIT;"); info['C_outcome'] = 'APPLIED'
            else:
                C.run("BEGIN;" + GS); assert op_check(C) == 0
                op_apply(C, op)                                            # uncommitted change, G shared still held
                D.send("BEGIN;" + GATE_X + " SELECT 1 FROM events WHERE event_id=1 FOR UPDATE;")
                info['D_blocked_on_C'] = wait_blocked('D')
                C.run("ROLLBACK;" if rollback == 'C' else "COMMIT;"); info['C_outcome'] = 'ROLLED_BACK' if rollback == 'C' else 'APPLIED'
                D.wait(); designate_finish(D); D.run("COMMIT;")
        finally:
            C.close(); D.close()
        info.update(state()); info['invariant_ok'] = invariant()
        assert info['invariant_ok'], 'invariant violated: a held/voided/transferred ticket is admissible in the offline snapshot'
        if order == 'D_first': assert info['C_blocked_on_D']
        else: assert info['D_blocked_on_C']
        return info
    return run

def main():
    global mon
    port = sh('docker', 'run', '-d', '--rm', '--name', name, '-e', 'POSTGRES_PASSWORD=poc', '-e', 'POSTGRES_HOST_AUTH_METHOD=trust', '-p', '127.0.0.1::5432', IMAGE).strip()
    try:
        for _ in range(60):
            if subprocess.run(['docker', 'exec', name, 'pg_isready', '-U', 'postgres'], capture_output=True).returncode == 0: break
            time.sleep(0.5)
        sh('docker', 'exec', name, 'psql', '-U', 'postgres', '-c', 'CREATE DATABASE poc;')
        ddl = "CREATE TABLE events(event_id int primary key); INSERT INTO events VALUES (1); CREATE TABLE tickets(ticket_id int primary key, status text); CREATE TABLE holds(ticket_id int primary key, reason text); CREATE TABLE devices(event_id int primary key); CREATE TABLE snapshots(snap int, ticket_id int); CREATE TABLE config(mode text);"
        sh('docker', 'exec', name, 'psql', '-U', 'postgres', '-d', 'poc', '-c', ddl)
        mon = Sess('MON')
        version = mon.run("SHOW server_version;")[0]
        print('postgres', version, 'container', name)
        # ---- control: CURRENT protocol (claim takes no gate): the race is real
        def control():
            reset(); C, D = Sess('C'), Sess('D'); info = {}
            try:
                C.run("BEGIN;"); assert op_check(C) == 0          # C reads 'no device' without any lock
                designate_body(D, use_gate=True); designate_finish(D); D.run("COMMIT;")   # D commits device + snapshot containing ticket 1
                op_apply(C, 'refund'); C.run("COMMIT;")            # C then commits its hold
            finally: C.close(); D.close()
            info.update(state()); info['invariant_ok'] = invariant(); assert not info['invariant_ok'], 'expected the race to violate the invariant'
            info['interpretation'] = 'RACE_REPRODUCED_UNDER_CURRENT_PROTOCOL (ticket 1 is both in the offline snapshot and refund-held)'; return info
        scenario('CONTROL current protocol: claim without gate vs designation', control)
        for op in ('refund', 'transfer', 'void'):
            for order in ('D_first', 'C_first'):
                scenario(f'PROPOSED {op} / {order}', make_pair(op, order))
        scenario('PROPOSED refund / D_first / D rolls back', make_pair('refund', 'D_first', rollback='D'))
        scenario('PROPOSED refund / C_first / C rolls back', make_pair('refund', 'C_first', rollback='C'))
        # event cancellation exception: voluntary kind refused after designation, cancellation kind still proceeds (and takes G shared)
        def cancel_exception():
            reset(devices=True); C = Sess('C'); info = {}
            try:
                C.run("BEGIN;" + GATE_S); dev = op_check(C); C.run("INSERT INTO holds VALUES (1,'EVENT_CANCELLATION'); COMMIT;")
            finally: C.close()
            info['device_present'] = dev; info.update(state()); assert dev == 1 and info['holds'] == '1'; info['interpretation'] = 'cancellation hold applied despite designation (exception preserved; the D-15 check is skipped for this kind)'; return info
        scenario('PROPOSED cancellation exception with existing designation', cancel_exception)
        def gate_off():
            reset(mode='off'); D = Sess('D')
            try: r = designate_body(D, True)
            finally: D.close()
            assert r == 'REFUSED_GATE_OFF' and int(mon.run('SELECT count(*) FROM devices;')[0]) == 0
            return {'designation': r, 'interpretation': 'MODEL ONLY: refusal logic is part of the design; production acquireGate() is a silent no-op when mode=off (verified by reading the source), so the designation service must check the mode itself'}
        scenario('PROPOSED gate mode off => designation refused', gate_off)
        def lock_relations():
            reset(); C, D = Sess('C'), Sess('D'); info = {}
            try:
                C.run("BEGIN;" + GATE_S); D.send("BEGIN;" + GATE_X); info['blocked'] = wait_blocked('D')
                rows = mon.run("SELECT mode||':'||granted FROM pg_locks WHERE locktype='advisory' AND classid=%d ORDER BY pid;" % NS)
                info['advisory_lock_rows'] = rows; C.run("COMMIT;"); D.wait(); D.run("COMMIT;")
                # two shared holders do not block each other (no throughput loss among claims/transfers/voids)
                C.run("BEGIN;" + GATE_S); D.run("BEGIN;" + GATE_S); info['shared_shared_concurrent'] = True; C.run("COMMIT;"); D.run("COMMIT;")
            finally: C.close(); D.close()
            assert info['blocked']; return info
        scenario('Recorded blocking relationships (shared vs exclusive, shared vs shared)', lock_relations)
    finally:
        if mon: mon.close()
        subprocess.run(['docker', 'rm', '-f', name], capture_output=True)
        left = sh('docker', 'ps', '-a', '--filter', 'name=' + name, '--format', '{{.Names}}', check=False).strip()
        json.dump({'poc': 'PoC-10', 'image': IMAGE, 'container': name, 'cleanup_leftover_containers': left, 'results': results, 'scope': 'lock protocol on a model schema; production code NOT executed'}, open(OUT, 'w'), indent=2)
    return 0 if all(r['result'] == 'PASS' for r in results) else 1
if __name__ == '__main__': sys.exit(main())

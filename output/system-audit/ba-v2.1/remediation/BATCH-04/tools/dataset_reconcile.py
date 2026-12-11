#!/usr/bin/env python3
"""BATCH-04 Standard Dataset v3.0 reconciliation and strict-idempotency tool (read-only on the databases).

  snapshot OUT.json     stable ids + business-value hashes of reservations/tickets/payments/counters/coupons/outbox
  compare A.json B.json fails (exit 1) if any stable id or business value differs; reports outbox/relay activity separately
  report OUT.json       manifest <-> DB reconciliation (scenarios, reservation ids, physical tickets vs purchased units, payments, states,
                        providers, retries, BATCH-03 baseline records)
It never writes to a database and prints no credentials, tokens or e-mail passwords. Uses `docker exec ... psql`.
"""
import hashlib, json, subprocess, sys, datetime, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[6]
MANIFEST = ROOT / 'output/system-audit/ba-v2.1/remediation/BATCH-04/evidence/dataset/seed-manifest-v3.json'

def q(container, db, sql):
    out = subprocess.run(['docker', 'exec', container, 'psql', '-U', 'postgres', '-d', db, '-tAc', sql], capture_output=True, text=True, encoding='utf-8')
    if out.returncode: raise SystemExit(f'psql failed: {out.stderr[:300]}')
    return out.stdout.strip()

def rows(sql, container='postgres-ticketing-platform', db='ticketing_platform'):
    return json.loads(q(container, db, f"select coalesce(json_agg(t),'[]'::json) from ({sql}) t") or '[]')

def one(sql, **kw):
    return q(kw.get('container', 'postgres-ticketing-platform'), kw.get('db', 'ticketing_platform'), sql)

def h(items):
    return hashlib.sha256(json.dumps(items, sort_keys=True, default=str).encode()).hexdigest()

def snapshot():
    tickets = rows("select ticket_id, ticket_type_id, event_id, reservation_id, status, price_cents, lower(owner_email) owner, source, coupon_id, reservation_expires_at, issued_at from tickets order by ticket_id")
    pays = rows("select payment_request_id, reservation_id, amount_cents, status, provider, created_at, completed_at, refunded_at from payment_requests order by payment_request_id")
    types = rows("select ticket_type_id, event_id, price_cents, quota, issued_count, reserved_count, bundle_size from ticket_types order by ticket_type_id")
    coupons = rows("select coupon_id, event_id, code, redeemed_count, active from coupons order by coupon_id")
    events = rows("select event_id, name, status, banner_url from events order by event_id")
    cols = one("select string_agg(column_name,',') from information_schema.columns where table_name='outbox_events'")
    outbox = rows("select count(*) total, count(*) filter (where published_at is not null) published from outbox_events")
    outbox_by_type = rows("select event_type, count(*) n from outbox_events group by 1 order by 1") if 'event_type' in cols else []
    identity = int(one("select count(*) from users", container='postgres-identity-service', db='identity_service') or 0)
    snap = {
        'takenAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'counts': {'events': len(events), 'ticketTypes': len(types), 'tickets': len(tickets), 'paymentRequests': len(pays), 'coupons': len(coupons),
                   'distinctReservations': len({t['reservation_id'] for t in tickets if t['reservation_id']}), 'identityUsers': identity},
        'hashes': {'tickets': h(tickets), 'payments': h(pays), 'ticketTypes': h(types), 'coupons': h(coupons), 'events': h(events),
                   'reservationIds': h(sorted({t['reservation_id'] for t in tickets if t['reservation_id']})), 'paymentIds': h([p['payment_request_id'] for p in pays]),
                   'ticketIds': h([t['ticket_id'] for t in tickets])},
        'statusCounts': {'tickets': {s: sum(1 for t in tickets if t['status'] == s) for s in sorted({t['status'] for t in tickets})},
                         'payments': {s: sum(1 for p in pays if p['status'] == s) for s in sorted({p['status'] for p in pays})}},
        'outbox': outbox, 'outboxByType': outbox_by_type,
    }
    return snap

def compare(a, b):
    A, B = json.load(open(a)), json.load(open(b))
    bad = []
    for k in A['counts']:
        if A['counts'][k] != B['counts'][k]: bad.append(f'count {k}: {A["counts"][k]} -> {B["counts"][k]}')
    for k in A['hashes']:
        if A['hashes'][k] != B['hashes'][k]: bad.append(f'hash {k} changed')
    if A['statusCounts'] != B['statusCounts']: bad.append('status counts changed')
    result = {'identical': not bad, 'differences': bad, 'outboxBefore': A['outbox'], 'outboxAfter': B['outbox'], 'outboxByTypeChanged': A['outboxByType'] != B['outboxByType'],
              'note': 'Outbox rows are relayed asynchronously by the scheduler; a change there without any other difference is relay activity, not a reseed.'}
    print(json.dumps(result, indent=2)); return 0 if not bad else 1

def report():
    m = json.load(open(MANIFEST, encoding='utf-8-sig'))['entries']
    tickets = rows("select ticket_id, ticket_type_id, reservation_id, status, price_cents, lower(owner_email) owner, created_at from tickets")
    pays = rows("select payment_request_id, reservation_id, amount_cents, status, provider, failure_reason from payment_requests")
    types = {t['ticket_type_id']: t for t in rows("select ticket_type_id, bundle_size, price_cents, quota, issued_count, reserved_count from ticket_types")}
    by_res = {}
    for t in tickets: by_res.setdefault(t['reservation_id'], []).append(t)
    pay_by_res = {}
    for p in pays: pay_by_res.setdefault(p['reservation_id'], []).append(p)
    manifest_res = set(); prev_res = set(); problems = []; per = []
    for sid, e in sorted(m.items()):
        rid = e.get('reservationId'); manifest_res.add(rid)
        if e.get('previousReservationId'): prev_res.add(e['previousReservationId'])
        ts = by_res.get(rid, []); ps = pay_by_res.get(rid, [])
        bundle = types.get(e.get('ticketTypeId'), {}).get('bundle_size', 1)
        want = e['quantity'] * bundle
        row = {'scenario': sid, 'kind': e.get('kind'), 'state': e.get('state'), 'reservationId': rid, 'purchasedUnits': e['quantity'], 'bundleSize': bundle,
               'physicalTickets': len(ts), 'expectedPhysical': want, 'ticketStatuses': sorted({t['status'] for t in ts}),
               'paymentIds': [p['payment_request_id'] for p in ps], 'paymentStatuses': [p['status'] for p in ps], 'providers': sorted({p['provider'] for p in ps}),
               'sumPriceCents': sum(t['price_cents'] for t in ts), 'manifestTotalCents': e.get('totalCents'), 'previousReservationId': e.get('previousReservationId')}
        if len(ts) != want: problems.append(f'{sid}: physical {len(ts)} != units*bundle {want}')
        if e.get('totalCents') is not None and row['sumPriceCents'] != e['totalCents']: problems.append(f'{sid}: ticket price sum {row["sumPriceCents"]} != manifest total {e["totalCents"]}')
        st = e.get('state')
        want_status = {'PAID': {'ISSUED'}, 'FREE_CONFIRMED': {'ISSUED'}, 'BUYER_CANCELLED': {'CANCELLED'}, 'EXPIRED_BY_SYSTEM': {'CANCELLED'}}.get(st)
        if want_status and set(row['ticketStatuses']) != want_status: problems.append(f'{sid}: state {st} but tickets {row["ticketStatuses"]}')
        if st == 'PAID' and 'COMPLETED' not in row['paymentStatuses']: problems.append(f'{sid}: PAID without a COMPLETED payment')
        per.append(row)
    all_res = set(by_res)
    extra = sorted(all_res - manifest_res)
    first_attempt = min(e['attemptStartedAt'] for e in m.values() if e.get('attemptStartedAt'))
    last_reserved = max(e['reservedAt'] for e in m.values() if e.get('reservedAt'))
    created = {r: min(t['created_at'] for t in ts) for r, ts in by_res.items()}
    iso = lambda v: datetime.datetime.fromisoformat(str(v).replace('Z', '+00:00')).astimezone(datetime.timezone.utc)
    baseline = sorted(r for r in extra if r not in prev_res and iso(created[r]) < iso(first_attempt))
    live_qa = sorted(r for r in extra if r not in prev_res and r not in baseline and iso(created[r]) > iso(last_reserved))
    unexplained = sorted(set(extra) - prev_res - set(baseline) - set(live_qa))
    state_counts = {}
    for r in per: state_counts[r['state']] = state_counts.get(r['state'], 0) + 1
    out = {
        'generatedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'manifestScenarios': len(m), 'plannedReservations': 195,
        'distinctReservationIdsInDb': len(all_res), 'manifestReservationIds': len(manifest_res), 'retriedPreviousReservationIds': len(prev_res),
        'reservationIdsNotInManifest': len(extra),
        'classification': {'batch03BaselineReservations': len(baseline), 'batch03BaselineTickets': sum(len(by_res[r]) for r in baseline),
                           'retriedSeedAttempts(previousReservationId)': len(prev_res), 'qaGeneratedReservations(after seeding: buyer UI live tests and demo holds)': len(live_qa),
                           'qaLiveRunTickets': sum(len(by_res[r]) for r in live_qa), 'unexplained': len(unexplained)},
        'unexplainedReservationIds': unexplained,
        'qaGeneratedReservations': {'note': 'Reservations created AFTER seeding by QA live tests (buyer UI) and by the demo active-hold utility. Documented here (external evidence) - the business rows are NOT labelled or altered and are NOT deleted.',
                                    'items': [{'reservationId': r, 'ticketStatuses': sorted({t['status'] for t in by_res[r]}), 'tickets': len(by_res[r]), 'owner': by_res[r][0]['owner'], 'createdAt': str(created[r])} for r in live_qa]},
        'isolationChecks': {'zzFixtureEventsLeft': int(one("select count(*) from events where name like 'ZZ-%'")),
                            'pendingPaymentRequests': int(one("select count(*) from payment_requests where status='PENDING'")),
                            'paymentRequestsOnZzEvents': int(one("select count(*) from payment_requests p where p.reservation_id in (select reservation_id from tickets t join events e on e.event_id=t.event_id where e.name like 'ZZ-%')"))},
        'manifestStates': state_counts, 'ticketsTotal': len(tickets), 'ticketStatus': {s: sum(1 for t in tickets if t['status'] == s) for s in sorted({t['status'] for t in tickets})},
        'paymentsTotal': len(pays), 'paymentByStatusProvider': rows("select status, provider, count(*) n, sum(amount_cents) cents from payment_requests group by 1,2 order by 1,2"),
        'failedPayments': [{'id': p['payment_request_id'], 'reservationId': p['reservation_id'], 'provider': p['provider'], 'reason': p['failure_reason'], 'inManifest': p['reservation_id'] in manifest_res, 'retriedScenario': p['reservation_id'] in prev_res} for p in pays if p['status'] == 'FAILED'],
        'counters': rows("select count(*) filter (where issued_count + reserved_count > quota) oversold, count(*) filter (where reserved_count < 0 or issued_count < 0) negative from ticket_types")[0],
        'counterMismatches': rows("select tt.ticket_type_id from ticket_types tt left join (select ticket_type_id, count(*) filter (where status='RESERVED') r, count(*) filter (where status='ISSUED') i from tickets group by 1) x using (ticket_type_id) where tt.reserved_count <> coalesce(x.r,0) or tt.issued_count < coalesce(x.i,0)"),
        'batch03Baseline': {'events': int(one('select count(*) from events')), 'ticketTypes': int(one('select count(*) from ticket_types')),
                            'ticketTypesCreatedBeforeBatch04Seeding': int(one(f"select count(*) from ticket_types where created_at < '{first_attempt}'")),
                            'ticketTypesAddedByDatasetV3': int(one(f"select count(*) from ticket_types where created_at >= '{first_attempt}'")),
                            'eventsWithBanner': int(one("select count(*) from events where banner_url is not null and banner_url <> ''")),
                            'identityUsers': int(one("select count(*) from users where email not like '%@example.test'", container='postgres-identity-service', db='identity_service')),
                            'identityQaGeneratedUsers(example.test, synthetic BATCH-02 live-spec accounts, locked by the spec cleanup; kept as external evidence)': int(one("select count(*) from users where email like '%@example.test'", container='postgres-identity-service', db='identity_service'))},
        'mockNote': 'MOCK payment amounts are demonstration values, not revenue.',
        'problems': problems, 'perScenario': per,
    }
    return out

if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'snapshot': json.dump(snapshot(), open(sys.argv[2], 'w'), indent=2); print('snapshot written', sys.argv[2])
    elif cmd == 'compare': sys.exit(compare(sys.argv[2], sys.argv[3]))
    elif cmd == 'report':
        r = report(); json.dump(r, open(sys.argv[2], 'w'), indent=2, default=str)
        print(json.dumps({k: v for k, v in r.items() if k not in ('perScenario',)}, indent=2, default=str)[:6000]); sys.exit(1 if r['problems'] else 0)
    else: print(__doc__); sys.exit(2)

# BA-05 — Use case specifications

**BA Baseline v2.1.1 — DECIDED_FOR_COURSE_SCOPE** · 09/12/2026. Quyết định BA được ủy quyền, không phải xác nhận của khách hàng/giảng viên. Implementation UNKNOWN; acceptance NOT_RUN.

## Use case overview
```mermaid
flowchart LR
 Buyer((Buyer)) --> UC1[UC-01 Buy ticket]
 Buyer --> UC5[UC-05 Transfer]
 Buyer --> UC7[UC-07 Waitlist]
 Buyer --> UC10[UC-10 Identity]
 Organizer((Organizer)) --> UC2[UC-02 Event management]
 Organizer --> UC8[UC-08 Coupon / guest]
 Organizer --> UC9[UC-09 Reporting]
 Organizer --> UC11[UC-11 Devices]
 Organizer --> UC12[UC-12 Cancel event]
 Staff((Staff device)) --> UC3[UC-03 Online scan]
 Staff --> UC4[UC-04 Offline sync]
 Admin((Admin)) --> UC6[UC-06 Refund]
 Admin --> UC10
 Admin --> UC12
 Provider((Payment provider)) --> UC6
 Provider --> UC1
```
This is a use-case overview rendered as Mermaid, not a UML interchange file. Detailed actor, trigger, pre/postconditions and exception oracles live in FSD. Each arrow denotes participation, not permission bypass.

## UC-01 — Mua và nhận vé

Actor: Buyer. Preconditions: Public sale eligible, verified account for reserve. Trigger: actor starts relevant action / scheduled job for system actor.

**Main flow:** Buyer search/filter → detail/type/quote → submit quantity/holder/coupon → system creates hold → pay → server confirms → issue → view QR.

**Extensions:** No quota: waitlist; 403 verify; 400 coupon; 429 cap; PENDING wait; failed release; cancel eligible; late success refund obligation.

**Postcondition:** only the eligible terminal result commits; for unresolved cases durable intermediate state remains, and for rejection no prohibited mutation. See individual FSD acceptance for exact state.

Trace: RES-01..05,EVT-04,07,08,TYP-02,PAY-01..06,08,10,TKT-01..04,08.

## UC-02 — Quản lý sự kiện

Actor: Organizer/Admin. Preconditions: Current authority. Trigger: actor starts relevant action / scheduled job for system actor.

**Main flow:** Create DRAFT → type/schedule/banner/category → publish → list/manage → edit allowed fields → cancel with reason if needed.

**Extensions:** Wrong scope404; validation400; committed dates409; cancellation no new sale, classify obligations and notify.

**Postcondition:** only the eligible terminal result commits; for unresolved cases durable intermediate state remains, and for rejection no prohibited mutation. See individual FSD acceptance for exact state.

Trace: EVT-01..10,TYP-01,NTF-02.

## UC-03 — Check-in online

Actor: Staff. Preconditions: Registered active device; event scope. Trigger: actor starts relevant action / scheduled job for system actor.

**Main flow:** Acquire key → scan → validate device/signature/event/window/revocation → allocate entry → return outcome/audit.

**Extensions:** Invalid key/device/signature/event/time deny; duplicate; same replay returns same; other payload conflict; no QR leak.

**Postcondition:** only the eligible terminal result commits; for unresolved cases durable intermediate state remains, and for rejection no prohibited mutation. See individual FSD acceptance for exact state.

Trace: CHK-01..05,08,09.

## UC-04 — Check-in offline và sync

Actor: Staff. Preconditions: Cache ready; designated gate. Trigger: actor starts relevant action / scheduled job for system actor.

**Main flow:** Network lost → local verify → durable queue → provisional display → reconnect → batch → reconcile ACKs and conflict.

**Extensions:** No cache or non-designated device means no provisional admission; network interrupted retry same UUID; sync at/after validUntil rejects; defensive conflicting-queue tests do not authorize multiple offline devices.

**Postcondition:** only the eligible terminal result commits; for unresolved cases durable intermediate state remains, and for rejection no prohibited mutation. See individual FSD acceptance for exact state.

Trace: CHK-06,07,08,09.

## UC-05 — Chuyển nhượng

Actor: Buyer. Preconditions: Owner; unused eligible ISSUED. Trigger: actor starts relevant action / scheduled job for system actor.

**Main flow:** Select ticket → enter recipient → confirm → atomically invalidate old/create new → notify → both views updated.

**Extensions:** Same recipient/count/cutoff/used/refund/cancel reject; concurrent scan cannot both succeed.

**Postcondition:** only the eligible terminal result commits; for unresolved cases durable intermediate state remains, and for rejection no prohibited mutation. See individual FSD acceptance for exact state.

Trace: TKT-03,05,CHK-05,NTF-01.

## UC-06 — Đối soát và hoàn tiền

Actor: Admin/System. Preconditions: Payment record and verified evidence. Trigger: actor starts relevant action / scheduled job for system actor.

**Main flow:** Lookup → classify PENDING/late success/eligible refund → durable alert at 5 minutes → bounded follow-up/ADMIN queue → persist refund request or evidence-backed disposition → provider call/query where supported → confirm only on provider evidence → update rights/report.

**Extensions:** Timeout/SLA is not terminal; no blind refund retry; query capability must be verified; invalid auth denied; voluntary cutoff; canceled event exception; no money for FREE/MOCK.

**Postcondition:** only the eligible terminal result commits; for unresolved cases durable intermediate state remains, and for rejection no prohibited mutation. See individual FSD acceptance for exact state.

Trace: PAY-03..07,09,10,TKT-06,EVT-10,RPT-01.

## UC-07 — Danh sách chờ

Actor: Buyer/System. Preconditions: ACTIVE verified buyer; not enough quota; sale open. Trigger: actor starts relevant action / scheduled job for system actor.

**Main flow:** Join WAITING → job chooses earliest fitting and account cap → real offer hold → notification → pay or decline/expire → terminal state.

**Extensions:** Cap exceeded, duplicate entry; large entry retains place; pending payment protected; event cancel stops offers.

ACTIVE unverified users may login and recover verification, but cannot create a new waitlist entry. A successful waiting-entry cancellation ends WAITING without creating/releasing a reservation; CONVERTED cannot be canceled through this use case.

**Postcondition:** only the eligible terminal result commits; for unresolved cases durable intermediate state remains, and for rejection no prohibited mutation. See individual FSD acceptance for exact state.

Trace: WLT-01..03,RES-03,05,NTF-01.

## UC-08 — Ưu đãi và khách mời

Actor: Organizer/Admin. Preconditions: Own event, valid type. Trigger: actor starts relevant action / scheduled job for system actor.

**Main flow:** Create/toggle coupon → buyer quote/reserve uses one redemption; independently invite valid guest list → issue all or none.

**Extensions:** Duplicate code; coupon exhaustion concurrent; insufficient guest quota; no QR list; waitlist priority.

**Postcondition:** only the eligible terminal result commits; for unresolved cases durable intermediate state remains, and for rejection no prohibited mutation. See individual FSD acceptance for exact state.

Trace: CPN-01..03,GST-01,TYP-02.

## UC-09 — Báo cáo

Actor: Organizer/Admin. Preconditions: Own event/current admin. Trigger: actor starts relevant action / scheduled job for system actor.

**Main flow:** Open event report → live stats/timeline → analytics range/timezone → export attendees/payments.

**Extensions:** 404 outside scope; report and analytics independently retry; CSV injection safe; correct money semantics.

**Postcondition:** only the eligible terminal result commits; for unresolved cases durable intermediate state remains, and for rejection no prohibited mutation. See individual FSD acceptance for exact state.

Trace: RPT-01..05.

## UC-10 — Danh tính và quản trị

Actor: User/Admin. Preconditions: Appropriate credential. Trigger: actor starts relevant action / scheduled job for system actor.

**Main flow:** Register → verify → login → refresh/profile → logout; forgot/reset; admin search → role/lock/unlock.

**Extensions:** Duplicate email; invalid/expired tokens; locked account; last admin guard; stale JWT denied sensitive actions.

**Postcondition:** only the eligible terminal result commits; for unresolved cases durable intermediate state remains, and for rejection no prohibited mutation. See individual FSD acceptance for exact state.

Trace: IDN-01..12.

## UC-11 — Quản lý thiết bị

Actor: Organizer/Admin. Preconditions: Current scope. Trigger: actor starts relevant action / scheduled job for system actor.

**Main flow:** Register event device → show key once → configure staff → list/last seen → revoke if lost.

**Extensions:** Organizer global denied; wrong event404; revoked key no acceptance, queue rejected visibly.

**Postcondition:** only the eligible terminal result commits; for unresolved cases durable intermediate state remains, and for rejection no prohibited mutation. See individual FSD acceptance for exact state.

Trace: CHK-01..03,CHK-07.

## UC-12 — Hủy sự kiện và phục hồi quyền lợi

Actor: Organizer/Admin/System. Preconditions: DRAFT/PUBLISHED eligible; reason. Trigger: actor starts relevant action / scheduled job for system actor.

**Main flow:** Cancel → stop sales/entry → classify unpaid/pending/captured/issued → notify → admin resolves full refund where eligible → preserve audit.

**Extensions:** Job interruption retry; late collection obligation; no automatic external bulk refund; no premature REFUNDED.

**Postcondition:** only the eligible terminal result commits; for unresolved cases durable intermediate state remains, and for rejection no prohibited mutation. See individual FSD acceptance for exact state.

Trace: EVT-03,10,PAY-06,07,10,TKT-08,NTF-02.

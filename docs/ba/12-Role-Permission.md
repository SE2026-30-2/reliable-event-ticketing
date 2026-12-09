# BA-12 — Role and permission matrix

**BA Baseline v2.0 — DECIDED_FOR_COURSE_SCOPE** · 09/12/2026. Quyết định BA được ủy quyền, không phải xác nhận của khách hàng/giảng viên. Implementation UNKNOWN; acceptance NOT_RUN.

Buyer is a business actor, not a separate JWT role; Staff uses `X-Device-Key`. Role/ownership and current ACTIVE authority checked server-side. Admin global grants only where explicit. No UI-only security.

| Action | Guest | USER | ORGANIZER | ADMIN | Device | Trace |
| --- | --- | --- | --- | --- | --- | --- |
| Public event/type/quote/view analytics event | Yes | Yes | Yes | Yes | Public only | EVT-04,TYP-02,RPT-04 |
| Register/login/forgot/reset | Yes | Yes | Yes | Yes | No | IDN-01..08 |
| Own profile/refresh/logout | No (refresh token separately) | Own | Own | Own | No | IDN-03,04,09 |
| Admin list/role/lock | No | No | No | All (last admin guard) | No | IDN-10..12 |
| Reserve/pay/waitlist/cancel hold | No | Verified own | Verified own | Verified own | No | RES-01..05,PAY-01..03,WLT-01..02 |
| Create event / upload image | No | No | Yes | Yes | No | EVT-01,09 |
| Manage event, schedule, type, coupon, guest | No | No | Own event | All | No | EVT-02,03,05..08,TYP-01,CPN-01..02,GST-01 |
| Read ticket detail/resend | No | Own | Own as buyer | All detail/resend explicitly | No | TKT-03,04 |
| Transfer ticket | No | Own eligible | Own eligible | Own eligible only | No | TKT-05 |
| Void/manage event tickets | No | No | Own event; no QR list | All; no QR list | No | TKT-06,07 |
| Refund & payment admin lookup | No | No | No | All eligible | No | PAY-07,09,10 |
| Create/list/revoke device | No | No | Own event; no global | All/global | No | CHK-01..03 |
| Submit scans | No | No JWT alone | No JWT alone | No JWT alone | Active scoped or global | CHK-04..09 |
| Reports / export / analytics | No | No | Own event | All | No | RPT-01..03,05 |

Protected resource access: invalid credentials 401; missing role/unverified/locked authority 403 (login locked 423); wrong ownership or hidden resource 404; business conflict 409. Check-in device outcomes per decision table. Test A/B, stale JWT after revocation, last ADMIN, global device, invalid and revoked keys.

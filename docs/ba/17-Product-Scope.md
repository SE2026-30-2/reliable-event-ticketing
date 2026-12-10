# BA-17 — Product scope and release boundary

**BA Baseline v2.1.1 — DECIDED_FOR_COURSE_SCOPE** · 09/12/2026. Quyết định BA được ủy quyền, không phải xác nhận của khách hàng/giảng viên. Implementation UNKNOWN; acceptance NOT_RUN.

## In scope (full release)
All 70 FR in 18-Feature-Catalog across 16 domains; 12 NFR, 18 policy decisions. Web and mobile support all user-facing capabilities (same business rules), DB/BE support system jobs and business integrity. Internal jobs do not require a dedicated user-facing screen unless the FR explicitly has status/management visibility. Includes event create/edit/category/banner/sales schedule, search/paging, analytics, lifecycle and exception handling. Offline provisional admission is limited to one online-designated event device with controlled replacement. Payment follow-up includes durable alerts and evidence-backed ADMIN disposition. New requirements are not claims that code is missing; Codex audits first.

## Out of scope (Won’t now)
Seat selection/seating maps, public resale marketplace, dynamic pricing, NFT/blockchain, real-money deployment, multi-region HA, external accounting/tax compliance, social login, edit profile/social network, domain universal links, partial refunds, multi-currency, bulk automatic refund to external provider, physical access hardware integration beyond camera/manual/keyboard scan, custom policy editor, guest email verification requirement before issuance, ticket-type editing after creation. Do not add without change record. Non-production fallback/manual admin workflow for cancellation/refund is part of scope, not a separate marketplace.

## Channel commitments
- Browser Web: buyer, organizer, admin, staff scan/manual/hardware keyboard if supported; browser camera permissions; durable queue.
- Native mobile Android/iOS: same user journeys with camera/manual scan, secure session/device-key storage, native queue persistence, external payment browser return/recovery, file share. No pixel parity mandate. Expo web/Playwright fixture is not native acceptance evidence.
- API: stable contract unless requirement delta; same permissions and invariant for direct requests. DB: durable state, transactional constraints; not prescribe physical schema. N/A at a layer must be justified by capability (e.g. internal expiry job has no own screen; queue persistence is client storage not server DB).

## Gates
BA baseline ready to audit, no per-policy review required from user. Product acceptance separate; test and stakeholder evidence not claimed. Any real production policy or external provider approval is outside this baseline.

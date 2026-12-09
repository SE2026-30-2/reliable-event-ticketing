# BA-13 — Business decision tables

**BA Baseline v2.0 — DECIDED_FOR_COURSE_SCOPE** · 09/12/2026. Quyết định BA được ủy quyền, không phải xác nhận của khách hàng/giảng viên. Implementation UNKNOWN; acceptance NOT_RUN.

Read tables top-down within each action. Validate request format first; authorization before reading/replaying protected resources; all failed mutations must leave invariant unchanged. Business outcomes for check-in use structured 200, protocol misuse uses conflict.

## Reserve or promote (FR-RES-01..05, WLT-03, GST-01)
| Condition | Decision | Effect |
| --- | --- | --- |
| No/invalid JWT | 401 | No mutation |
| Insufficient role/locked/unverified per policy | 403 | No mutation |
| Unknown or not visible resource | 404 | No disclosure |
| Event not sale eligible | 409 | No hold; guest exception DRAFT allowed |
| quantity/bundle or fields invalid | 400 | No hold |
| Account activeReserved+N>10 or request rate exceeded | 429 | No hold; direct reserve rate only |
| Quota insufficient | 409 | Suggest waitlist if applicable |
| Eligible waiting entry would fit quota | 409 direct/guest | Prioritize first fitting; promotion checks cap |
| Coupon invalid/exhausted | 400 | No redemption |
| All pass | 201 RESERVED or ISSUED GUEST | Atomic quota, snapshot, one redemption when applicable |

## Payment create / settlement
| Condition | Decision | Effect |
| --- | --- | --- |
| Caller not owner | 404 | No existing payment data |
| Existing owner payment | Return same payment | No new charge |
| No existing payment and expired/canceled/not eligible | 409 | No charge |
| Amount zero | FREE COMPLETED | Durable issuance trigger |
| Mock enabled and positive amount | Simulated outcome | No real external money |
| VNPay positive amount | PENDING | Signed payment link |
| Verified collection and eligible hold | COMPLETED | Issue once |
| Verified terminal no collection | FAILED | Release eligible hold |
| Timeout/unverified provider | PENDING/unchanged | Reconcile; no premature release |
| Verified collection, no fulfillment | REFUND_REQUIRED | Track obligation; no new issue |
| Persistence failure | 5xx | No success acknowledgment; rollback/retry |

## Refund / void
| Condition | Decision | Effect |
| --- | --- | --- |
| Non-admin requests provider refund | 403 | No provider call |
| MOCK/FREE/GUEST money not collected | 409 refund | VOID if admission withdrawal needed, no real refund |
| Voluntary case cutoff violated or any current entitlement used | 409 | No provider call |
| Canceled event/fulfillment failure, verified VNPay collection | Eligible admin exception | Record reason, full refund only |
| Eligible voluntary, all unused, cutoff satisfied | Eligible | Record refund request, block access/transfer |
| Provider unknown / timeout | Unresolved | No REFUNDED; query after 20s, no blind resend |
| Verified full refund | REFUNDED | Invalidate live entitlement, release only unissued hold, report money |
| Manager VOID | VOID | No implied monetary refund |

## Check-in new scan / replay
| Condition | Outcome / status | Side effects |
| --- | --- | --- |
| Malformed request/batch | 400 | No business acceptance |
| Missing/unknown device | 200 DEVICE_NOT_FOUND | Independent audit; no replay data |
| Revoked device | 200 DEVICE_REVOKED | Independent audit; no replay data |
| Active same device + exact canonical key/payload | 200 prior result | No additional audit entry/count |
| Active different device or payload reuses key | 409 single / item protocol error | No prior data disclosure; no ACCEPTED |
| Bad signature/unknown signing key | 200 INVALID_SIGNATURE | Audit, no entry |
| Event mismatches device | 200 WRONG_EVENT | Audit, no entry |
| Event canceled | 200 EVENT_CANCELLED | Audit, no entry (TO-BE) |
| Event DRAFT/COMPLETED | 200 EVENT_NOT_ACTIVE | Audit, no entry (TO-BE) |
| Server time outside [from,until) | 200 EXPIRED_WINDOW | Audit, no entry |
| Ticket void/refunded/transferred or refund unresolved | 200 TICKET_VOIDED | Audit, no entry |
| All entries used | 200 DUPLICATE | Audit, no entry |
| Eligible | 200 ACCEPTED | Allocate next entry number atomically |

## Transfer
Wrong owner→404; not ISSUED, already used, event canceled, refund unresolved, same recipient, count>=2 or now>=cutoff→409; malformed email→400. All pass → atomic replacement, old QR rejected, new QR only recipient's account/delivery, same entitlement/quota. Race with check-in/void/refund must never create both new and invalidated rights.

## Cancellation dispositions
Unpaid hold→release; pending provider→protect and reconcile; collected but not fulfilled→REFUND_REQUIRED; previously issued paid→retain history, block check-in, admin refund obligation; FREE/GUEST→block admission, no real cash refund; waitlist WAITING→cancel, protected OFFERED pending→resolve first; notifications dedup. Repeated job/cancel cannot double release or double refund.

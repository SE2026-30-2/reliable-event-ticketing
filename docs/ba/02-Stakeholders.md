# BA-02S — Stakeholder map and interview plan

**BA Baseline v2.1.1 — DECIDED_FOR_COURSE_SCOPE** · 09/12/2026. Quyết định BA được ủy quyền, không phải xác nhận của khách hàng/giảng viên. Implementation UNKNOWN; acceptance NOT_RUN.

## Stakeholder map
```mermaid
flowchart LR
 B[Buyer] --> R[Reliable Event Ticketing]
 O[Organizer] --> R
 S[Check-in Staff] --> R
 A[Platform Admin] --> R
 R <--> P[VNPay sandbox / mock]
 R --> E[Email provider]
 D[Dev and QA] -. verify .-> R
```
| Stakeholder | Need | Conflict | Decision | Planned question/evidence |
| --- | --- | --- | --- | --- |
| Buyer | Giá và trạng thái rõ | Giữ lâu vs quota | PD-01/02/16 | Quan sát checkout, hỏi hiểu TTL/pending không |
| Organizer | Kiểm soát nguồn cung | Doanh thu vs refund | PD-03/12 | Diễn tập hủy và refund, ghi khó khăn |
| Staff | Vào cổng nhanh | Offline vs trùng vật lý | PD-04/05/13 | Diễn tập 2 devices, quan sát conflict |
| Admin | Quyền quản trị | Quyền rộng vs privacy | PD-08/12/15 | Kiểm thử permission và audit |
| Provider VNPay | Kết quả xác thực | Callback chậm | PD-02/12/13 | Sandbox contract, không dùng tài khoản thật |
| Email provider | Delivery | Timeout vs resend | PD-17 | Fake SMTP failure, delivery state |
| VNPay/provider operations | Query/callback capability and late settlement evidence | Provider interface limits, transaction lookup, delayed callbacks | BA v2.1 / PAY-06,10 | Confirm documented sandbox capabilities; do not infer support from desired cadence |
| Dev/QA | Yêu cầu testable | Scope vs deadline | PD-09/10/18 | Review fixtures, dependency và acceptance |

## Discovery procedure
Recruit representative roles if available, record consent, date, questions, observations, evidence, conflicts and CR ID if change is necessary. These are planned interviews; no invented participation or approval. If no real users are available, use labelled role-play UAT with team members, not external stakeholder evidence.

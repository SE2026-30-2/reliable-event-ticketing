# BA-02 — Product Requirements Document

**BA Baseline v2.1.1 — DECIDED_FOR_COURSE_SCOPE** · 09/12/2026. Quyết định BA được ủy quyền, không phải xác nhận của khách hàng/giảng viên. Implementation UNKNOWN; acceptance NOT_RUN.

## Product vision
Một hệ thống giúp người mua sở hữu vé đúng quyền, organizer quản lý được nguồn cung và doanh thu, nhân viên cổng xác thực được vé ngay cả khi kết nối gián đoạn, đồng thời không che giấu trạng thái chưa chắc chắn.

## Personas / jobs to be done
| Persona (role model, not interview result) | Job | Product value |
|---|---|---|
| Buyer | Tìm sự kiện, giữ vé, trả tiền, nhận vé, theo dõi ngoại lệ | Biết mình đã mua gì và phải làm gì tiếp |
| Organizer | Thiết lập sự kiện, quota, ưu đãi, vận hành cổng, báo cáo | Không vượt sức chứa, kiểm soát quyền |
| Staff | Quét, phân loại outcome, xử lý khi mạng yếu | Quyết định nhanh nhưng không nhầm local provisional với server |
| Admin | Quản lý quyền, xử lý thanh toán, refund và sự cố | Giữ audit, không mất tiền/quyền lợi |

## Journey map
| Stage | Buyer action | System promise | Failure recovery / trace |
|---|---|---|---|
| Discover | Search, category, detail | Public visibility, pricing/availability rõ | Empty/loading/retry; EVT-04/08 |
| Reserve | Quantity, holder, coupon | Giá snapshot, TTL, quota nguyên tử | 400/403/409/429, waitlist; RES-01..05 |
| Pay | Chọn phương thức theo cấu hình | Không tin giá/return browser, pending rõ | Query/reconcile, no repeat charge; PAY-01..10 |
| Receive | View ticket QR | Chỉ issued eligible, email bổ trợ | Paid-not-issued retry/recovery, resend; TKT-01/03/04/08 |
| Attend | Present QR | Server outcome chính thức | Provisional offline, sync conflict; CHK-04..09 |
| Exceptions | Transfer/refund/cancel | Quyền và tiền không mâu thuẫn | TKT-05/06, EVT-10, PAY-07/10 |

## BA v2.1.1 operating decisions
ACTIVE users may sign in before email verification so they can recover access, resend verification and resolve existing payment obligations. Verification is required before creating a new reservation, waitlist entry or payment. Reservation rejection precedence is fixed in the SRS and decision table. Payment uncertainty remains visible and durable through the defined ADMIN follow-up. Offline provisional admission has one online-designated device per event. Bundle totals use integer arithmetic and stable remainder allocation.

## MVP and full-release
MVP Must được đánh dấu trong catalog/backlog; Should vẫn in scope full release. Ưu tiên risk-first: quota/payment/QR/authorization trước polish. Không mở rộng seat-map, public resale hay social login. Web/mobile parity theo capability không pixel parity.

## Discovery and prototype plan
- Checkout prototype: người dùng phân biệt RESERVED/PENDING/COMPLETED nhưng chưa ISSUED; ghi câu trả lời thực tế, không giả kết quả.
- Thin slice: barrier cạnh tranh một vé trên DB thật; kiểm chứng count và HTTP.
- Offline rehearsal: hai máy, một QR, reconnect trước/sau window, xác nhận cách xử lý xung đột.
- Organizer UAT: publish/cancel, refund obligation, báo cáo CSV; Admin UAT: refund timeout và role revocation.
- Tiêu chí product outcome lấy từ BRD và NFR, không tự đặt tỷ lệ chuyển đổi hoặc doanh thu khi thiếu baseline.

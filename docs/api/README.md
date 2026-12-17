# API Documentation

> Bản này thay thế README cũ (liệt kê `/api/auth/*`, `/api/events*`, `/api/tickets/*` — **không tồn tại**). Danh sách dưới đây được đối chiếu với các `@*Mapping` của controller (BATCH-13 CP-02, 2026-12-17). Chi tiết request/response:
> - Ticketing: [ticketing-platform.md](ticketing-platform.md)
> - Identity: [identily-service.md](identily-service.md) (tên tệp giữ nguyên để không phá liên kết)
>
> Trạng thái triển khai: một số route thuộc BATCH-09/10/11 có trong mã nhưng **chưa có trên Development** cho tới khi Development Upgrade V27–V29 hoàn tất. Xem `docs/design/batch-13/coordination/backend-capability-matrix.md`.

Ký hiệu: 🔓 công khai · 👤 đăng nhập · ✉ email đã xác minh · 🧑‍💼 ORGANIZER của sự kiện hoặc ADMIN · 🛡 ADMIN · 📟 `X-Device-Key`.

## Identity Service (cổng 8087; qua NGINX: `/api/user/*`)
`POST /api/user/register|login|refresh|logout` · `GET /api/user/me` · `POST /api/user/email/verify`, `/email/verify/resend` · `POST /api/user/password/forgot|reset` · 🛡 `GET /api/user/admin/users[/{id}]`, `PATCH …/{id}/status`, `PATCH …/{id}/roles` · `GET /.well-known/jwks.json`.
Nội bộ (không dùng từ client): `POST /internal/v1/authority/check`, `/internal/audit-source/*`.

## Ticketing Platform (cổng 8091)
- **Sự kiện:** 🔓 `GET /api/event`, `GET /api/event/{id}` · 🧑‍💼 `POST /api/event`, `PATCH /api/event/{id}`, `GET /api/manage/events` · ảnh: 🔓 `GET /api/event-images/{id}`, 🧑‍💼 `POST /api/manage/event-images`.
- **Loại vé & giá:** 🔓 `GET /api/event/{id}/ticket-types`, 🧑‍💼 `POST /api/event/{id}/ticket-types`, 🔓 `GET /api/ticket-types/{id}/quote`.
- **Coupon:** 🧑‍💼 `POST|GET /api/manage/events/{id}/coupons`, `PATCH …/{couponId}`.
- **Đặt chỗ & vé:** ✉ `POST /api/ticket-types/{id}/reservations` · 👤 `GET /api/reservations/{id}`, `POST /api/reservations/{id}/cancel`, `GET /api/my/tickets`, `GET /api/ticket/{id}`, `POST /api/ticket/{id}/resend|transfer` · 🧑‍💼 `PATCH /api/ticket/{id}/status`, `GET /api/event/{id}/tickets`, `POST /api/manage/events/{id}/guests`.
- **Waitlist:** ✉ `POST /api/ticket-types/{id}/waitlist` · 👤 `GET /api/my/waitlist`, `DELETE /api/waitlist/{entryId}`.
- **Thanh toán:** 👤 `GET /api/payment/capabilities`, `GET /api/payment/requests/by-reservation/{id}`, `POST /api/payment/vnpay/sync/{txnRef}` · ✉ `POST /api/payment/requests` · 🔓 `GET /api/payment/vnpay/ipn` (nhà cung cấp) · 🛡 `POST /api/payment/requests/{id}/refund`.
- **Admin payments:** 🛡 `GET /api/admin/payments[/{id}|/by-reservation/{rid}|/{id}/provider-events|/{id}/financial-cases]`, `GET /api/admin/payments/financial-cases[/{caseId}]`, `POST …/financial-cases/{caseId}/acknowledge|dispositions`.
- **Check-in:** 📟 `POST /api/checkin`, `/api/checkin/batch`, `GET /api/checkin/device/session|records` · 🧑‍💼 `POST|GET /api/checkin/devices`, `PATCH …/{id}/revoke`, `GET /api/checkin/events/{id}/stats|timeline|analytics|records` · 📟 `POST /api/checkin/offline/authority|lease|bundle|sync` · 🛡 `POST /api/checkin/offline/designations[/{id}/activate|snapshot|revoke|expire|close|recovery-import]`, `GET …/designations/bundle-keys`, `GET …/designations/{id}/review` (theo `SecurityConfig`; xem GAP-20 trong register điều phối về chênh lệch với BA).
- **Báo cáo & phân tích:** 🧑‍💼 `GET /api/manage/events/{id}/report|analytics|attendees.csv|payments.csv`, 🔓 `POST /api/event/{id}/views`.
- **Thông báo email:** 🧑‍💼 `GET /api/manage/events/{id}/notifications`.
- 🔓 `GET /.well-known/jwks.json`; nội bộ `/internal/audit-source/*`.

## Audit Service (qua NGINX: `/api/admin/audit/**`; cổng 8092 không công bố ra host) — 🛡
`GET /api/admin/audit/events[/{id}]`, `/resources/{type}/{id}/timeline`, `/actors/{id}/timeline`, `/correlations/{cid}`, `/ingestion-failures`, `/reconciliation/status|runs|items`, `GET /api/admin/audit/export`, `POST /api/admin/audit/replay`, `POST|GET /api/admin/audit/reconciliation/items/{itemId}/reviews`.

## Xác thực
`Authorization: Bearer <access token>` (lấy từ `POST /api/user/login`; làm mới bằng `/api/user/refresh`). Thiết bị check-in dùng `X-Device-Key`. Lỗi **ticketing-platform** có dạng `{timestamp,status,error,message,code?}` (`shared/web/error/ErrorResponse.java`); client phân nhánh theo `code` khi có, không theo `message`. Lỗi **identity-service** có dạng `{message,details[]}` (không có `code`/`status`); phân nhánh theo HTTP status. Chi tiết offline check-in: [ticketing-platform.md](ticketing-platform.md#check-in-offline-batch-08).

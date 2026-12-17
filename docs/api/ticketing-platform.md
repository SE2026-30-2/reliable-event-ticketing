# Reliable Event Ticketing - Ticketing Platform API Reference

Base URL `http://localhost:8091`. Swagger UI: `/swagger-ui.html`, OpenAPI: `/api-docs`. Định dạng JSON, thời gian ISO-8601 UTC.

**Xác thực**: 🔓 công khai · 👤 `Authorization: Bearer <JWT>` của **bất kỳ tài khoản** `identity-service` (người mua) · 🔑 JWT có `ROLE_ADMIN` **hoặc** `ROLE_ORGANIZER` (ký hiệu 🔑 trong tài liệu này; ORGANIZER chỉ với **sự kiện của mình**, sự kiện khác trả `404`) · 🛡 chỉ `ROLE_ADMIN` (dùng ở hoàn tiền) · 📟 header `X-Device-Key`. Với 👤, JWT chỉ cho biết *ai* gọi; việc *có sở hữu* đặt chỗ/vé đó hay không do server kiểm tra, và "không phải của bạn" luôn trả `404` (không phải `403`) để không dò được id.

**Lỗi** (mọi endpoint): `{ "timestamp", "status", "error", "message" }`.

| Status | Khi nào |
|---|---|
| 400 | validation thất bại (`message` nối các lỗi); mã giảm giá không dùng được (`message` nêu lý do); `forceOutcome` khi chưa bật |
| 401 | thiếu/sai/hết hạn JWT |
| 403 | không đủ role; email chưa xác minh khi đặt chỗ; organizer đòi thiết bị toàn cục |
| 404 | không tồn tại **hoặc không thuộc quyền của bạn** (sự kiện của organizer khác, vé của người khác, sự kiện nháp) |
| 409 | hết vé, sự kiện chưa/không mở bán, chuyển trạng thái vé không hợp lệ, vé không chuyển nhượng được, đã ở danh sách chờ, coupon trùng mã, reservation không còn thanh toán được (đã xử lý/hết hạn) |
| 429 | vượt rate limit theo IP (có `Retry-After`) hoặc tài khoản đang giữ quá nhiều vé `RESERVED` |

Mọi response có header `X-Correlation-Id` (gửi header này lên để dùng id của bạn; ≤64 ký tự `A-Za-z0-9._-`). Header cũng được expose cho CORS cùng `Retry-After`.

## Events (module catalog)

| | Endpoint | Auth |
|---|---|---|
| Tạo event | `POST /api/event` | 🔑 |
| Liệt kê công khai | `GET /api/event?q=&category=&page=&size=` | 🔓 |
| Sự kiện tôi quản lý | `GET /api/manage/events?q=&status=&category=&page=&size=` | 🔑 (ADMIN: tất cả; ORGANIZER: của mình) |
| Chi tiết | `GET /api/event/{eventId}` | 🔓 (chỉ khi `PUBLISHED` và chưa kết thúc; nháp/đã hủy/đã kết thúc: chỉ người quản lý với quyền hiện hành, còn lại `404`) |
| Sửa / xuất bản / hủy | `PATCH /api/event/{eventId}` | 🔑 (đúng chủ) |

`POST /api/event` body: `{ "name": string (≤160 code point), "venue"? (≤200), "description"? (≤4000), "bannerUrl"?, "startsAt": instant (tương lai), "endsAt": instant (> startsAt), "status"?: "DRAFT" | "PUBLISHED" (mặc định PUBLISHED), "category"?: MUSIC | SPORTS | SEMINAR | ARTS | COMMUNITY | OTHER (mặc định OTHER), "salesStartAt"?, "salesEndAt"? (cùng có hoặc cùng không; `salesStartAt < salesEndAt ≤ endsAt`) }` → `201`. `bannerUrl`: HTTPS hợp lệ hoặc `/api/event-images/{uuid}` (≤500); `data:`, `file:`, `ftp:`, `javascript:`, `//host`, HTTP khác bị `400` (`http://localhost` chỉ khi `ticketing.catalog.banner.allow-local-http=true`, mặc định tắt). Server không tải URL. Người tạo là chủ sự kiện (lấy từ JWT, không từ body); **email chủ không lộ trong response**:

```json
{ "eventId": "uuid", "name": "Rock Night", "venue": "Hanoi Arena", "description": "…", "bannerUrl": null,
  "startsAt": "2030-12-01T18:00:00Z", "endsAt": "2030-12-01T23:00:00Z", "status": "PUBLISHED",
  "category": "MUSIC", "salesStartAt": null, "salesEndAt": null, "createdAt": "…", "cancelledAt": null, "cancelReason": null }
```

Response không có `organizerId`/email chủ và không có người hủy. Banner cũ không an toàn (http:, javascript:…) được trả `bannerUrl = null`; giá trị trong DB không bị sửa.

`GET /api/event` chỉ trả sự kiện `PUBLISHED` có `endsAt > now`, sớm nhất trước (`startsAt ASC, id ASC`). Không có `page`/`size`: mảng cũ (tối đa 100). Có `page` (từ 0) và/hoặc `size` (mặc định 20, kẹp tối đa 100): `{ content, page, size, totalElements, totalPages, first, last }`; `page < 0`, `size < 1` hoặc không phải số → `400`; trang vượt cuối → `content=[]` với `totalElements` đúng. `q` (cắt khoảng trắng, không phân biệt hoa thường, khớp tên hoặc địa điểm; `%` `_` `\` là ký tự thường), `category` (đúng tên enum viết hoa, sai → `400`). Điều kiện lọc dùng chung cho dữ liệu và tổng số.

`GET /api/manage/events`: ORGANIZER chỉ thấy sự kiện của mình (so khớp email không phân biệt hoa thường), ADMIN thấy tất cả, mọi trạng thái; sắp xếp `startsAt DESC, id DESC`; `status` và `q` lọc trước khi phân trang. Không tham số: mảng cũ. USER `403`, chưa đăng nhập `401`; Identity lỗi → `503` (đóng an toàn).

`PATCH /api/event/{eventId}`: mọi trường tùy chọn, chỉ phần gửi lên đổi. Đổi trạng thái hợp lệ: `DRAFT → PUBLISHED | CANCELLED`, `PUBLISHED → CANCELLED`, còn lại `409`; `status=CANCELLED` bắt buộc `cancelReason` (1..500 code point, sai → `400`); hủy lần hai là no-op (giữ nguyên `cancelledAt`/`cancelReason`/người hủy). Khi đã có bất kỳ vé nào (mọi trạng thái) `startsAt`/`endsAt` bị khóa (`409`; gửi lại đúng thời điểm cũ ở bất kỳ định dạng nào không phải thay đổi). Sự kiện đã `CANCELLED`, `COMPLETED` hoặc đã kết thúc (kể cả nháp) không sửa/xuất bản/hủy/thêm loại vé được (`409`). Lịch bán: `salesStartAt` và `salesEndAt` phải gửi cùng nhau (thiếu một mốc → `400`); `clearSalesSchedule=true` xóa lịch (không kèm mốc mới). Thời điểm làm tròn xuống micro giây. Lỗi dữ liệu → `400`, vi phạm quy tắc trạng thái → `409`, sự kiện không thuộc về bạn → `404`.

### Ảnh bìa

`POST /api/manage/event-images` (multipart `file`, ADMIN/ORGANIZER) → `201 Created` (header `Location` = url) `{ "url": "/api/event-images/{uuid}", "thumbnailUrl": "…?variant=thumbnail" }`; chỉ PNG/JPEG giải mã được, ≤5 MiB (vượt → `413` `ErrorResponse`), ≤20.000.000 pixel; ảnh được chuẩn hóa JPEG (banner ≤1600×900, thumbnail ≤480×270) và lưu trong object storage riêng tư. `GET /api/event-images/{uuid}[?variant=thumbnail|banner]` công khai, `X-Content-Type-Options: nosniff`, cache bất biến; id lạ → `404`; storage lỗi → `503`.

## Ticket types

| | Endpoint | Auth |
|---|---|---|
| Tạo | `POST /api/event/{eventId}/ticket-types` | 🔑 |
| Liệt kê | `GET /api/event/{eventId}/ticket-types` | 🔓 |

Body: `{ "name" (≤120 code point), "priceCents": **bắt buộc**, số nguyên 0..floor((2^53−1)/10), thiếu/âm/thập phân/chuỗi → `400`, "quota": ≥1, "validFrom", "validUntil", "maxEntries"?: 1..50, "bundleSize"?: 1..20 }` — `validUntil > validFrom` (nếu không `400`), `bundleSize ≤ quota`, giá trị ngoài miền bị `400` (không clamp); `validFrom/validUntil` là khung check-in, được ký cố định vào QR của mọi vé thuộc loại này; `maxEntries` = số lượt vào mỗi vé (ký vào QR, claim `me`); `bundleSize` = số vé bán chung một đơn vị giá. **`priceCents` đếm theo 1/100 đồng** (VNPay): vé 50.000 ₫ = `5000000`. Chỉ chủ sự kiện/ADMIN tạo được (`404` nếu không; USER `403`; chưa đăng nhập `401`); sự kiện đã hủy/hoàn tất/đã kết thúc → `409`. `201`:

```json
{ "ticketTypeId": "uuid", "eventId": "uuid", "name": "GA", "priceCents": 100000,
  "quota": 5, "issuedCount": 0, "remaining": 5, "validFrom": "…", "validUntil": "…",
  "maxEntries": 1, "bundleSize": 1 }
```

`remaining` = quota − đã bán − **đang giữ chỗ** (số thực sự đặt được ngay). Loại vé của sự kiện nháp chỉ người quản lý xem được.

### `GET /api/ticket-types/{ticketTypeId}/quote?quantity=1..10&coupon=CODE` 🔓

Báo giá chỉ đọc (không giữ chỗ): `{ unitPriceCents, ticketCount, grossCents, discountCents, totalCents, couponCode }`. Mã sai/hết hạn/hết lượt/không áp dụng → `400` kèm lý do. Sự kiện không `PUBLISHED` hoặc đã kết thúc → `404` (không lộ giá/mã của nháp, sự kiện đã hủy hay đã diễn ra). Dùng cùng `PriceCalculator` với đặt chỗ nên số hiển thị đúng bằng số bị tính.

## Đặt chỗ và vé

### `POST /api/ticket-types/{ticketTypeId}/reservations` 👤

Body: `{ "quantity": 1..10, "holderName": string, "holderEmail": email, "couponCode"?: string }` → `201`. `quantity` là số **đơn vị** (loại vé bundle cho `quantity × bundleSize` vé). Cần **email đã xác minh** (`403` nếu chưa). Chỉ đặt được cho sự kiện `PUBLISHED` chưa kết thúc (`409`). Khi đang có người trong danh sách chờ vừa với số vé trống, người mua thường nhận `409` (quota thuộc về hàng đợi). Vé được **gắn với tài khoản đang đăng nhập** (`ownerEmail` = `sub` của JWT, chữ thường); mọi `ownerEmail` trong body bị bỏ qua. `holderName`/`holderEmail` chỉ là người dùng vé/nơi nhận email và có thể khác chủ tài khoản (tặng vé). Giới hạn: 10 request/phút/IP và tối đa 10 vé `RESERVED` cùng lúc cho mỗi **tài khoản** — vượt thì `429`:

```json
{ "reservationId": "uuid", "totalCents": 2500000, "discountCents": 2500000,
  "tickets": [ { "ticketId": "uuid", "status": "RESERVED", "reservationId": "uuid",
                 "reservationExpiresAt": "…", "issuedAt": null, "qrPayload": null, "…": "…" } ] }
```

Giữ quota đến `reservationExpiresAt`. `409` nếu vượt phần còn lại.

Thứ tự kiểm tra: `401` → `403` → `404` (không có loại vé/sự kiện) → `409` (sự kiện chưa/không mở bán, đã kết thúc, nháp, đã hủy) → `429` (vượt trần tài khoản) → `409` (hết vé) → `409` (ưu tiên danh sách chờ) → `400` (mã giảm giá). Trần là **10 vé vật lý `RESERVED`** của tài khoản (không phải 10 đơn hay 10 bundle; `quantity × bundleSize`), tính cả vé giữ của sự kiện đã hủy cho tới khi thật sự được nhả. Chờ khoá quá `ticketing.reservation.lock-timeout-ms` (mặc định 5000 ms) → `503` + `Retry-After`, giao dịch rollback hoàn toàn. Giá phân bổ theo **toàn bộ vé của đơn** (PD-16): đơn giá 10001, bundle 2, 2 đơn vị → `[5001, 5001, 5000, 5000]`.

### `GET /api/reservations/{reservationId}` 👤

Chỉ **chủ đơn** (không có ngoại lệ cho ADMIN); đơn không tồn tại hoặc của người khác → `404`. Chủ chưa xác minh email vẫn đọc được đơn của mình. Trả `{ reservationId, eventId, ticketTypeId, status, physicalTicketCount, quantity, totalCents, expiresAt, serverTime, paymentStatus, canCancel, canPay }`; `status` ∈ `HELD | PAYMENT_PENDING | AWAITING_ISSUANCE | REFUND_REQUIRED_UNRELEASED | EXPIRED_UNRELEASED | CANCELLED | FULFILLED`. `totalCents` = tổng giá các vé đã lưu; `quantity` là `null` khi không suy ra chắc chắn; giá gốc/giảm giá không được lưu nên không trả. `canCancel`/`canPay` chỉ mang tính gợi ý. Client đếm ngược theo `serverTime`/`expiresAt`, không theo đồng hồ máy.

### `POST /api/reservations/{reservationId}/cancel` 👤

Chủ đơn huỷ giữ chỗ chưa thanh toán → `204` (cũng `204` khi lặp lại sau khi đơn đã được nhả mà chưa từng phát hành). `404` nếu không phải đơn của bạn (kiểm tra sở hữu trước mọi thành công idempotent); `409` nếu có thanh toán `PENDING`/`COMPLETED` bảo vệ đơn hoặc đơn đã phát hành; `503` khi chờ khoá quá hạn. Hết hạn giữ chỗ: `now >= reservationExpiresAt`.

### `GET /api/ticket/{ticketId}` 👤

Chỉ chủ vé hoặc ADMIN; người khác nhận `404` như vé không tồn tại. Vé tạo trước khi có tài khoản (không có `ownerEmail`) chỉ ADMIN đọc được.

Trả `Ticket`: `ticketId, ticketTypeId, eventId, ownerEmail, holderName, holderEmail, status, statusReason, reservationId, reservationExpiresAt, issuedAt, validFrom, validUntil, qrPayload, source (PURCHASE|GUEST|TRANSFER), maxEntries, transferCount, priceCents`. `qrPayload` chỉ có khi `status = ISSUED` **và** `canDisplayQr = true` (không có khi sự kiện đã hủy hoặc vé đang được bảo vệ hoàn tiền); `statusReason` được trung hòa (không lộ email người nhận/người dùng khác).

Trường bổ sung (BATCH-06, chỉ thêm, do server tính — client không tự suy luận từ trạng thái): `canDisplayQr, canTransfer, canResend, canVoid, unavailableReasonCode (NOT_ISSUED | TRANSFERRED | CANCELLED | VOIDED | REFUNDED | EVENT_CANCELLED | REFUND_IN_PROGRESS | ALREADY_USED | USAGE_UNCERTAIN | TRANSFER_CLOSED | TRANSFER_LIMIT | TRANSFERS_DISABLED), transferDeadline, remainingTransfers, financialProtection, nonFinancial, rootTicketId, transferredFrom`. Các cờ chỉ mang tính tư vấn; mọi thao tác đều kiểm tra lại trong khóa. Lỗi `409` của chuyển nhượng/void/resend có thêm trường `code` ổn định (ngoài `message`), thêm `MANUAL_REFUNDED_NOT_ALLOWED`, `SELF_TRANSFER`; chuyển trạng thái sai trả `ILLEGAL_STATUS_TRANSITION`.

`status`: `RESERVED` → `ISSUED` | `CANCELLED`; `ISSUED` → `VOID` | `REFUNDED` | `TRANSFERRED`.

### `POST /api/ticket/{ticketId}/transfer` 👤

Body `{ "toEmail": email, "holderName"?: string }`. Chủ vé chuyển cho tài khoản khác: vé này → `TRANSFERRED` (QR chết ngay tại cổng), người nhận có **vé mới** (id mới, QR mới, email gửi cho họ). Trả `{ oldTicketId, newTicketId, toEmail }` — **không trả QR mới**. `409` nếu vé không `ISSUED`, đã chuyển đủ số lần, đã/đúng hạn chót chuyển nhượng (`startsAt − cutoff`, so sánh chặt), sự kiện đã hủy, đã quét vào (`ALREADY_USED`), chưa thể chứng minh chưa dùng (`USAGE_UNCERTAIN`), đang hoàn tiền, hoặc người nhận là chính bạn; người khác gọi → `404`. 5 request/phút/IP. Chi tiết cơ chế: [business-flows.md](../business-flows.md#4-thu-hồi-thiết-bị-void-vé-chuyển-nhượng).

### `GET /api/my/tickets` 👤

Vé của chính bạn, **mới nhất trước** (sắp xếp cố định phía server). Phân trang Spring: `?page=0&size=20`, trả `Page<Ticket>`.

### `POST /api/ticket/{ticketId}/resend` 👤

Gửi lại email vé (kèm ảnh QR) tới `holderEmail`. Chỉ chủ vé hoặc ADMIN (người khác `404`); vé không ở `ISSUED`, sự kiện đã hủy hoặc đang hoàn tiền → `409` (kèm `code`). Trả `202` (email được gửi bất đồng bộ qua Kafka, topic `ticket-resend-requested`). Giới hạn 5 request/phút/IP.

### `PATCH /api/ticket/{ticketId}/status` 🔑

Body `{ "status": "VOID", "reason": string (1..500, bắt buộc) }`. **`REFUNDED` không còn đặt thủ công được** (→ `409 MANUAL_REFUNDED_NOT_ALLOWED`; nó chỉ là hệ quả của hoàn tiền đã được nhà cung cấp xác nhận); `TRANSFERRED` chỉ qua chuyển nhượng. Chỉ hợp lệ từ `ISSUED`, ngược lại `409`; vé đã có lượt vào `ACCEPTED` → `409 ALREADY_USED`, không chứng minh được chưa dùng (thiết bị offline) → `409 USAGE_UNCERTAIN`, đang có yêu cầu hoàn tiền → `409 REFUND_IN_PROGRESS`; người thực hiện được ghi vào `statusReason`; vé của sự kiện không thuộc quyền bạn → `404`. Phát `ticket-voided` (kèm người giữ vé → họ nhận email).

### `GET /api/event/{eventId}/tickets` 🔑

Phân trang Spring (`?page=0&size=20`), trả `Page<Ticket>` **với `qrPayload = null`** (QR là của người giữ vé).

## Danh sách chờ

| | Endpoint | Auth |
|---|---|---|
| Vào hàng đợi | `POST /api/ticket-types/{id}/waitlist` `{quantity 1..10, holderName, holderEmail}` | 👤 (email đã xác minh) |
| Của tôi | `GET /api/my/waitlist` | 👤 |
| Rời / từ chối lời mời | `DELETE /api/waitlist/{entryId}` | 👤 |

Từ chối lời mời mà đơn đang được thanh toán bảo vệ → `409` và mục vẫn `OFFERED` (không bị huỷ âm thầm). Một tài khoản đang chạm trần giữ chỗ **không bị loại khỏi hàng đợi**: lượt phát lời mời được thử lại ở chu kỳ sau.

Entry: `{ entryId, ticketTypeId, quantity, status: WAITING|OFFERED|CONVERTED|EXPIRED|CANCELLED, reservationId, failureReason, offeredAt, createdAt }`. `409` nếu vé đang còn (hãy đặt chỗ), đã ở trong hàng, hoặc quá 5 hàng đợi. `OFFERED` có `reservationId` — đưa người dùng tới `/checkout/{reservationId}`. 10 request/phút/IP.

## Quản lý (ORGANIZER / ADMIN, đúng chủ sự kiện) — `/api/manage/events/{eventId}/…`

| | Endpoint |
|---|---|
| Tạo / liệt kê coupon | `POST|GET …/coupons` |
| Bật/tắt coupon | `PATCH …/coupons/{couponId}` `{active}` |
| Khách mời | `POST …/guests` |
| Báo cáo | `GET …/report`, `GET …/attendees.csv`, `GET …/payments.csv` |

- **Coupon** body: `{ code (3-40 ký tự A-Z0-9_-), type: PERCENT|FIXED, value (PERCENT 1..100; FIXED = cents/đơn vị vé), ticketTypeId?, maxRedemptions?, validFrom?, validUntil? }`. `409` nếu trùng mã trong sự kiện. Lượt dùng tính **mỗi reservation** và trả lại khi reservation bị hủy.
- **Khách mời** body: `{ ticketTypeId, guests: [{ name, email }] (1..200) }` → `201` danh sách vé (**không kèm QR**). Tất cả hoặc không (quota không đủ → `409`). Cho cả sự kiện nháp, không cho sự kiện đã hủy/kết thúc.
- **Báo cáo** `…/report`: `{ eventId, name, generatedAt, ticketTypes: [{ ticketTypeId, name, priceCents, quota, issued, reserved, remaining, refunded, voided, guests, checkedIn, revenueCents }], totals: { ticketsIssued, guestTickets, refunded, voided, checkedIn, noShow, collectedCents, refundedCents, netRevenueCents, couponDiscountCents } }`. CSV: `text/csv; charset=UTF-8`, có BOM, ô bắt đầu bằng `= + - @` được thêm `'`.
- `GET /api/manage/events` liệt kê sự kiện bạn quản lý (ở mục Events).

## Thanh toán (module payment: mock hoặc VNPay)

### `POST /api/payment/requests` 👤

Body: `{ "reservationId": uuid, "forceOutcome"?: "COMPLETED" | "FAILED" }`. **Không có số tiền**: server tính = tổng giá (đã chốt lúc đặt chỗ, sau coupon) của các vé còn `RESERVED`, và trả lại trong `amountCents`; trường lạ như `amountCents` trong body bị bỏ qua. Chỉ **chủ reservation** gọi được — cả khi gọi lại để lấy kết quả cũ; người khác nhận `404`. Reservation không tồn tại → `404`; đã `ISSUED`/`CANCELLED` hoặc đã hết hạn (kể cả khi job quét chưa chạy) → `409`. `201`:

```json
{ "paymentRequestId": "uuid", "reservationId": "uuid", "amountCents": 2500000, "status": "COMPLETED",
  "createdAt": "…", "completedAt": "…", "provider": "MOCK", "txnRef": null, "paymentUrl": null, "failureReason": null }
```

- `status`: `PENDING`, `COMPLETED`, `FAILED`, `REFUND_REQUIRED`, `REFUNDED`. `provider`: `MOCK`, `VNPAY` hoặc `FREE` (đơn 0 đồng, hoàn tất ngay không qua cổng).
- **Idempotent theo `reservationId`**: gọi lại trả kết quả cũ, không tính tiền lần hai.
- Phản hồi chỉ để UI hiển thị; vé chuyển `ISSUED`/`CANCELLED` sau khi event `payment-completed/failed` được catalog xử lý (bất đồng bộ, thường < 1–2 giây) — hãy poll `GET /api/ticket/{id}`.
- **Chế độ `mock`**: kết quả có ngay trong response. `forceOutcome` chỉ dùng được khi `ticketing.payment.allow-force-outcome=true` (demo), ngược lại `400`; bỏ trống thì theo tỉ lệ `ticketing.payment.success-rate`.
- **Chế độ `vnpay`**: trả `status: "PENDING"`, `provider: "VNPAY"`, `txnRef` và `paymentUrl` (link trang thanh toán VNPay, đã ký, hết hạn cùng reservation) — frontend chuyển hướng người mua tới đó. Gọi lại khi payment còn mở trả **cùng một** link; `forceOutcome` bị `400`.
- Rate limit 20 request/phút/IP.

### `GET /api/payment/capabilities` 👤
Phương thức thanh toán **dành cho người gọi hiện tại**: `{ "methods": [{ "code": "VNPAY"|"MOCK", "environment": "VNPAY_SANDBOX"|"VNPAY_PRODUCTION"|"MOCK_SIMULATED", "purpose": "CUSTOMER"|"TEST" }] }`, VNPAY luôn đứng trước. MOCK chỉ xuất hiện khi MOCK bật và (checkout khách hàng mở hoặc email người gọi nằm trong `authorized-accounts`). FREE không bao giờ do client chọn.

`POST /api/payment/requests` nhận thêm trường tùy chọn `method` (`VNPAY` | `MOCK`; giá trị khác → `400`). Mặc định VNPAY, nếu không khả dụng thì MOCK khi người gọi được phép. MOCK không được phép → `403`; VNPay chưa bật khởi tạo hoặc số tiền ngoài giới hạn giao thức VNPay → `409`; gọi lại với `method` khác payment đã tồn tại → `409` (payment cũ không bị đổi nhà cung cấp); tổng bằng 0 → tự động FREE với mọi `method`. `forceOutcome` bị `400` khi không được bật; môi trường production tắt MOCK và `forceOutcome`.

### Trạng thái buyer (`statusDetail`)
`status` giữ nguyên (`PENDING|COMPLETED|FAILED|REFUND_REQUIRED|REFUNDED`); `statusDetail` ∈ `AWAITING_PAYMENT | UNDER_REVIEW | PAID | FAILED | REFUND_PENDING | REFUND_PROCESSING | REFUNDED` là nguồn duy nhất để hiển thị. Hết hạn/callback thiếu/không tìm thấy/timeout **không bao giờ** thành `FAILED` (D-01); tham số return của trình duyệt không phải xác nhận thanh toán.

### Refund bắt buộc có lý do
`POST …/refund` nhận body `{ "reason": "…" }`, bắt buộc, sau trim 1..500 ký tự, nếu không `400`. Refund tự nguyện bị `409` khi không xác lập được việc sử dụng vé (D-15): có thiết bị được chỉ định cho sự kiện (BRule-012) khi cửa soát vé đã mở nên quét offline có thể chưa về server; thu hồi thiết bị, hết cửa sổ hay thời gian trôi qua không chứng minh đã đồng bộ. Không dùng ngưỡng thời gian im lặng. Refund còn bị `409` ("disabled") khi `ticketing.payment.vnpay.refund-enabled=false` (mặc định). Trạng thái refund: `NONE|CLAIMED|SUBMITTING|UNCONFIRMED|CONFIRMED|REJECTED`.

### API quản trị tài chính 🛡
`GET /api/admin/payments` (lọc `status, provider, environment, reconciliationState, refundState, q`; `page`, `size` ≤ 100), `GET /api/admin/payments/{id}/provider-events` (sự kiện đã làm sạch), `GET /api/admin/payments/{id}/financial-cases`, `GET /api/admin/payments/financial-cases` (lọc `state, type, severity, overdue`), `GET …/financial-cases/{caseId}` (case + lịch sử + payment), `POST …/financial-cases/{caseId}/acknowledge` (`{reason?}`), `POST …/financial-cases/{caseId}/dispositions` (`{action, reason, evidenceType?, evidenceReference?}`; `action` ∈ `RECORD_ACTION | RECHECK_PROVIDER | NON_FINANCIAL_CLOSE | EXTERNAL_REFUND_RECORDED`). Lịch sử xử lý chỉ ghi thêm; không có endpoint ép payment sang `FAILED`; `EXTERNAL_REFUND_RECORDED` cần bằng chứng và không ghi `REFUNDED`.

### `GET /api/payment/requests/by-reservation/{reservationId}` 👤
Trạng thái payment của một reservation (chỉ chủ reservation; người khác `404`). Chỉ khi bật VNPay, ngược lại `404`.

### `POST /api/payment/vnpay/sync/{txnRef}` 👤
Khi người mua quay về từ VNPay, server hỏi lại VNPay bằng `querydr` có chữ ký và trả trạng thái hiện tại. Nếu VNPay chưa phản hồi, trạng thái được giữ nguyên. Đơn đóng vì hết hạn vẫn được kiểm tra trong 30 phút đầu. Chỉ chủ payment.

### `GET /api/payment/vnpay/ipn` 🔓
Callback server→server của VNPay (**công khai vì VNPay không có JWT — xác thực bằng chữ ký HMAC-SHA512**). Với callback xử lý được, trả HTTP 200 với `{"RspCode","Message"}`: `00` thành công, `01` không có đơn, `02` đã xử lý (gửi lặp), `04` sai số tiền, `97` sai chữ ký. Thành công chỉ khi cả `vnp_ResponseCode` và `vnp_TransactionStatus` đều `00`. Nếu không lưu được settlement hoặc outbox, request trả non-2xx để VNPay gửi lại; hệ thống không báo thành công trước khi lưu hoàn tất. URL này phải là địa chỉ HTTPS công khai, đăng ký trong cổng merchant của VNPay.

### `POST /api/payment/requests/{paymentRequestId}/refund` 🛡
Chỉ ADMIN. Khi VNPay xác nhận hoàn tiền toàn phần cho payment VNPay `COMPLETED`, payment và vé đã phát hành chuyển `REFUNDED` trong cùng giao dịch, hoặc hệ thống hủy giữ chỗ cho vé chưa phát hành. Sau đó outbox phát `payment-refunded`. API trả `409` nếu payment không đủ điều kiện hoặc phản hồi VNPay chưa xác nhận hoàn tiền. Trong 20 giây đầu kể từ khi gửi yêu cầu, lần gọi lại báo đang chờ. Sau đó lần gọi lại tra cứu xác nhận của VNPay.

### `GET /api/admin/payments/by-reservation/{reservationId}` 🛡

Chỉ ADMIN: tra cứu payment của bất kỳ tài khoản nào bằng reservation UUID. Trả `PaymentRequestResponse` như API tạo payment, không gọi gateway hoặc thay đổi trạng thái. Không phụ thuộc bật online payment; hỗ trợ các payment VNPay/FREE/MOCK đã được lưu. API buyer ở trên vẫn chỉ cho chủ reservation.

### `GET /api/admin/payments/{paymentRequestId}` 🛡

Chỉ ADMIN: tra cứu toàn hệ thống bằng payment UUID, cùng response và phạm vi provider như endpoint trên. Với cả hai API quản trị: anonymous `401`, USER/ORGANIZER `403`, UUID sai `400`, không có payment `404`. Màn quản trị cần triển khai cùng backend có `AdminPaymentController`.

## Thiết bị check-in (module checkin)

### `POST /api/checkin/devices` 🔑

Body `{ "label": string, "eventId"?: uuid|null }` → `201`. ORGANIZER **bắt buộc** `eventId` của sự kiện mình (thiếu → `403`, sự kiện của người khác → `404`); chỉ ADMIN được tạo thiết bị dùng cho mọi sự kiện:

```json
{ "deviceId": "uuid", "label": "Gate A", "eventId": null, "apiKey": "…" }
```

`apiKey` chỉ xuất hiện **một lần**; server chỉ lưu SHA-256. Nếu có `eventId`, thiết bị chỉ được check-in vé của sự kiện đó (vé sự kiện khác trả `WRONG_EVENT`).

### `GET /api/checkin/devices?eventId=` 🔑

Thiết bị của một sự kiện (`[{ deviceId, label, eventId, status, createdAt, revokedAt, lastSeenAt }]`; không bao giờ có key). Bỏ `eventId` = tất cả thiết bị — chỉ ADMIN (`403` cho organizer).

### `PATCH /api/checkin/devices/{deviceId}/revoke` 🔑

Thu hồi vĩnh viễn. Trả `{ deviceId, label, eventId, status, createdAt, revokedAt, lastSeenAt }`; `404` nếu không tồn tại **hoặc không thuộc sự kiện bạn quản lý** (thiết bị toàn cục: chỉ ADMIN).

## Check-in

Xác thực bằng 📟 `X-Device-Key`. Endpoint **luôn trả 200 với outcome có cấu trúc** cho mọi kết quả nghiệp vụ (kể cả key sai/bị thu hồi) — không dùng 401/409 cho các trường hợp này.

### `POST /api/checkin`

Body: `{ "qrPayload": string, "idempotencyKey": uuid, "clientCheckinAt": instant }` (cả ba bắt buộc). Phản hồi:

```json
{ "ticketId": "uuid|null", "outcome": "ACCEPTED", "detail": "First accepted scan", "serverReceivedAt": "…", "entryNo": 1 }
```

- `idempotencyKey` do client sinh cho **mỗi lần quét**; gửi lại cùng key trả lại đúng bản ghi cũ.
- `ticketId` lấy từ claims đã xác minh chữ ký (không nhận ticketId do client gửi); `null` khi payload không hợp lệ.

### `POST /api/checkin/batch`

Body: mảng `SubmitCheckinRequest` (1..500 phần tử). Trả mảng kết quả **cùng thứ tự**, mỗi phần tử độc lập (một phần tử lỗi nghiệp vụ không ảnh hưởng phần tử khác). Dùng để xả hàng đợi offline.

### Outcome

| Outcome | Ý nghĩa |
|---|---|
| `ACCEPTED` | lần quét hợp lệ (lượt `entryNo` của vé; vé dùng một lần chỉ có lượt 1) |
| `DUPLICATE` | vé đã dùng hết số lượt vào (`maxEntries`) |
| `INVALID_SIGNATURE` | chữ ký sai / payload không giải mã được |
| `WRONG_EVENT` | thiết bị được đăng ký cho một sự kiện khác với sự kiện của vé |
| `EXPIRED_WINDOW` | thời điểm server nhận nằm ngoài `validFrom..validUntil` của vé |
| `TICKET_VOIDED` | vé bị void/refund/**chuyển nhượng** (kể cả bị void ngay giữa lúc kiểm tra và ghi) |
| `DEVICE_NOT_FOUND` | thiếu/không khớp `X-Device-Key` |
| `DEVICE_REVOKED` | thiết bị đã bị thu hồi |

Thứ tự ưu tiên kiểm tra: xem [architecture.md](../architecture.md#check-in-chống-dùng-lại-vé-offline).

### `GET /api/checkin/events/{eventId}/stats` 🔑

```json
{ "eventId": "uuid", "totalIssued": 1, "acceptedCount": 1, "duplicateCount": 1,
  "deviceRejectedCount": 0, "invalidCount": 0 }
```

`totalIssued` = số vé hiện còn hợp lệ (`ISSUED`); `acceptedCount` = số **lượt** vào được chấp nhận (vé nhiều lượt vào đóng góp nhiều lần). `deviceRejectedCount` = `DEVICE_NOT_FOUND + DEVICE_REVOKED`; `invalidCount` = `INVALID_SIGNATURE + WRONG_EVENT + EXPIRED_WINDOW + TICKET_VOIDED`. Chỉ tính các bản ghi có `event_id` (lần quét giải mã được QR). Chỉ đúng chủ sự kiện/ADMIN (`404` nếu không).

### `GET /api/checkin/events/{eventId}/timeline?bucketMinutes=15` 🔑

`[{ bucketStart, accepted, duplicate, rejected }]` theo thời gian, cũ trước, bỏ qua khung không có lần quét; `bucketMinutes` 1..1440. Tính theo lúc quét tại cổng (giờ thiết bị, bị chặn không muộn hơn lúc server nhận) — xem [business-flows.md](../business-flows.md#5-dashboard-và-timeline).

## Khóa công khai

### `GET /.well-known/jwks.json` 🔓

JWK Set chứa public key RS256 dùng ký QR (`kid = ticket-service-key-1`). Check-in app tải và cache để tự xác minh chữ ký **offline** trên thiết bị (server luôn xác minh lại khi nhận). Dạng JWK Set chuẩn, `kid` khớp tiền tố của QR; app tải lại khi gặp `kid` lạ. Đây là khóa của `catalog`, độc lập với JWKS của `identity-service`.

## Kafka (nội bộ)

Xem bảng topic trong [architecture.md](../architecture.md#giao-tiếp-giữa-các-module-kafka--outbox). Payload là JSON; các trường chính:

| Topic | Trường |
|---|---|
| `ticket-reserved` | `eventId, ticketId, reservationId, eventIdFk, ticketTypeId, reservationExpiresAt, reservedAt` |
| `ticket-issued` | `eventId, ticketId, eventIdFk, ticketTypeId, holderName, holderEmail, qrPayload, validFrom, validUntil, issuedAt` |
| `ticket-voided` | `eventId, ticketId, eventIdFk, status (VOID/REFUNDED/TRANSFERRED), reason, changedAt, holderName, holderEmail` |
| `ticket-resend-requested` | cùng trường với `ticket-issued` (consumer: notification, gửi lại email vé) |
| `payment-completed` | `eventId, paymentRequestId, reservationId` |
| `payment-failed` | `eventId, paymentRequestId, reservationId, reason` |
| `payment-refunded` | `eventId, paymentRequestId, reservationId` (consumer: catalog, vé `ISSUED → REFUNDED`) |
| `waitlist-offered` | `eventId, entryId, holderName, holderEmail, reservationId, eventName, ticketCount, expiresAt` (consumer: notification, email link thanh toán) |

(`eventId` ở đây là id của *message* outbox, còn `eventIdFk` là id của sự kiện (event) mà vé thuộc về.)

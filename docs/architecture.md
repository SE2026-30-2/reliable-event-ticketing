# Kiến Trúc Hệ Thống

## Tổng Quan

Hệ thống sử dụng kiến trúc microservices với event-driven architecture (Kafka).

```
┌─────────────────┐
│    Frontend     │
│   (React)       │
│   Port: 5173    │
└────────┬────────┘
         │
         │ HTTP/REST
         │
    ┌────┴──────────────────────┐
    │                           │
┌───▼──────────────┐  ┌────────▼───────────┐
│ Identity Service │  │ Ticketing Platform │
│   Port: 8087     │  │    Port: 8091      │
│                  │  │                    │
│ - Authentication │  │ - Catalog Module   │
│ - Authorization  │  │ - Payment Module   │
│ - JWT Provider   │  │ - Checkin Module   │
│                  │  │ - Notification     │
└─────────┬────────┘  └────────┬───────────┘
          │                    │
          │                    │
    ┌─────▼────────────────────▼─────┐
    │      Apache Kafka Broker       │
    │         Port: 9092             │
    └────────────┬───────────────────┘
                 │
    ┌────────────▼───────────────────┐
    │   PostgreSQL (one container)   │
    │  - identity_service (5436)     │
    │  - ticketing_platform (5436)   │
    └────────────────────────────────┘
```

## Services

### Identity Service
- **Trách nhiệm:** Xác thực và phân quyền người dùng
- **Database:** PostgreSQL (identity_service)
- **Technology:** Spring Boot 3.3, Spring Security, JWT
- **Port:** 8087

### Ticketing Platform (Modular Monolith)
- **Trách nhiệm:** Quản lý toàn bộ nghiệp vụ bán vé
- **Database:** PostgreSQL (ticketing_platform)
- **Technology:** Spring Boot 3.3, Spring Data JPA, Kafka
- **Port:** 8091

#### Modules:
1. **Catalog Module**
   - Quản lý sự kiện (Event)
   - Quản lý vé (Ticket)
   - Inventory management

2. **Payment Module**
   - Mock payment provider
   - VNPay integration
   - Payment reconciliation

3. **Check-in Module**
   - QR code generation & validation
   - Check-in status tracking

4. **Notification Module**
   - Email notifications
   - Ticket delivery
   - Event reminders

## Event-Driven Architecture

Services giao tiếp thông qua Kafka events:

### Giao tiếp giữa các module (Kafka + Outbox)

Producer ghi sự kiện vào bảng outbox trong cùng transaction nghiệp vụ; relay `@Scheduled` đẩy lên Kafka (at-least-once), consumer phải khử trùng. Tên topic là hợp đồng dùng chung (nguồn: `docker/kafka/provision.sh:39-41`, `application.properties` của từng service). Payload từng topic xem [api/ticketing-platform.md](api/ticketing-platform.md#kafka-nội-bộ).

| Topic | Producer | Consumer (group) |
|---|---|---|
| `ticket-reserved` | catalog | (không có consumer trong mã hiện tại) |
| `ticket-issued` | catalog | notification (`ticketing-platform-notification`) |
| `ticket-voided` | catalog | notification; checkin (`ticketing-platform-checkin`) |
| `ticket-resend-requested` | catalog | notification |
| `waitlist-offered` | catalog | notification |
| `payment-completed`, `payment-failed`, `payment-refunded` | payment | catalog (`ticketing-platform-catalog`) |
| `email-verification-requested`, `password-reset-requested` | identity-service | notification |

Mỗi topic có thêm `<topic>.DLT`. Các sự kiện kiểm toán đi theo topic riêng `audit.events.*.v1` (không thuộc bảng trên).

### Luồng mua vé (đặt chỗ, thanh toán, phát hành)

```
1. User đặt chỗ  → POST /api/ticket-types/{id}/reservations (vé RESERVED, giữ quota đến reservationExpiresAt)
2. User thanh toán → POST /api/payment/requests (MOCK / VNPAY / FREE)
3. Payment hoàn tất → outbox phát "payment-completed" (thất bại: "payment-failed")
4. Catalog nhận event → vé ISSUED, sinh QR, phát "ticket-issued"
5. Notification nhận "ticket-issued" → gửi email vé
```

### Check-in chống dùng lại vé (offline)

Thứ tự quyết định của `POST /api/checkin` (`SubmitCheckinApplicationService`, Javadoc dòng 39-43): xác thực thiết bị (key lạ/đã thu hồi → outcome `DEVICE_NOT_FOUND`/`DEVICE_REVOKED`, không bao giờ đọc kết quả cũ) → tra cứu lặp theo `idempotencyKey` gắn với thiết bị + dấu vân tay nội dung (khác thiết bị/nội dung → `409 CHECKIN_REQUEST_CONFLICT`) → chữ ký QR → phạm vi sự kiện của thiết bị → nhận vào có khóa (trạng thái sự kiện, cửa sổ hiệu lực, danh sách vé hợp lệ, hold, số lượt, kiểm tra lại thiết bị). Bảng outcome: [api/ticketing-platform.md](api/ticketing-platform.md#outcome).

Quét offline (BATCH-08): thiết bị được ADMIN chỉ định (designation) cho một sự kiện, kích hoạt, nhận trust bundle đã ký và lease định kỳ; quan sát offline đồng bộ qua `POST /api/checkin/offline/sync`. Đồng bộ chỉ ghi nhận/đối soát, không tự cấp quyền. Chi tiết endpoint: [api/ticketing-platform.md](api/ticketing-platform.md#check-in-offline-batch-08).

## Database Schema

### Identity Service
- `users` - Thông tin người dùng (cột roles qua `user_roles`)
- `user_roles` - Vai trò của người dùng (`USER`, `ORGANIZER`, `ADMIN`)
- `refresh_tokens`, `user_tokens` - refresh token và token xác minh email/đặt lại mật khẩu (chỉ lưu hash)
- `outbox_events` - outbox Kafka

### Ticketing Platform
- `events`, `ticket_types`, `tickets`, `coupons`, `waitlist_entries` - catalog
- `payment_requests`, `payment_provider_events`, `payment_financial_cases` - payment
- `checkin_devices`, `checkin_records`, `offline_designations`, `offline_snapshots`, `offline_observations`, `offline_sync_batches` - check-in và offline
- `notification_deliveries` - notification
- `outbox_events` - outbox Kafka

Danh sách đầy đủ và quy ước migration: [database.md](database.md).

## Security

- **JWT Authentication:** Identity Service issue JWT tokens
- **JWKS Endpoint:** Ticketing Platform validate tokens qua JWKS
- **Role-Based Access:** ADMIN endpoints được bảo vệ bởi role check

## Monitoring & Observability

- **Actuator:** Health checks trên tất cả services
- **Kafka UI:** Monitor Kafka topics và consumers
- **Database:** Direct access qua localhost ports cho debugging

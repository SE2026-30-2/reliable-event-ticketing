# Ma trận quyền — reliable event ticketing

`Yes` là authority nghiệp vụ, không phải frontend visibility. `A` = Admin; `O` = Organizer; `U` = User; `G` = Guest; `D` = Device.

| Capability | G | U | O | A | D / external | Evidence |
|---|---:|---:|---:|---:|---|---|
| Xem/catalog/public event và analytics | Yes | Yes | Yes | Yes | Public | `permissions.json:5-12`; `SecurityConfig.java:131` |
| Register/login/forgot/reset | Yes | Yes | Yes | Yes | No | `permissions.json:16-20`; `identity/.../SecurityConfig.java:100-103` |
| Own profile/refresh/logout | No | Own, ACTIVE | Own, ACTIVE | Own, ACTIVE | No | `identity/.../SecurityConfig.java:103`; `PD-08` |
| Quản lý users/roles/status | No | No | No | All | No | `identity/.../SecurityConfig.java:102`; `AdminUserController.java:51-58` |
| Reserve ticket / waitlist mới | No | Verified own | Verified own | Verified own | No | `TicketController.java:59-70`; `WaitlistController.java:38-54` |
| Tạo payment mới | No | Verified own theo BA | Verified own theo BA | Verified own theo BA | No | BA `PD-08`; implementation payment chưa gate `PaymentController.java:38-42` |
| Hủy hold/waitlist hiện có | No | Own, ACTIVE | Own, ACTIVE | Only where granted | No | `TicketController.java`/waitlist ownership; BA `permissions.json:142-149` |
| Resolve/payment obligation hiện có | No | Own, ACTIVE | Own, ACTIVE | All current-authority scope | VNPay IPN HMAC | `PaymentController.java:48-62`; `PD-08` |
| Tạo event/upload image | No | No | Yes | Yes | No | `SecurityConfig.java:105-106`; `EventController.java:40-64` |
| Quản lý event của mình | No | No | Own event | All | No | `EventAccessApplicationService.java:23-38` |
| Tạo/đổi ticket type/coupon/guest | No | No | Own event | All | No | `SecurityConfig.java:107-110`; `GuestController.java:35-42` |
| Xem ticket detail/resend | No | Own | Own as buyer | All eligible; resend stored holderEmail | No | `TicketController.java:62-92` |
| Transfer ticket | No | Own eligible | Own eligible | Own eligible only | No | `TicketController.java:94-99`; BA `permissions.json:78-84` |
| Void ticket/manage event tickets | No | No | Own event | All | No | `TicketController.java:102-123`; `SecurityConfig.java:109` |
| Refund/payment admin lookup | No | No | No | All eligible | HMAC callback separate | `SecurityConfig.java:102,119`; `AdminPaymentController.java:15-25` |
| Tạo/list/revoke device | No | No | Own event; global denied | All/global | No | `CheckinDeviceController.java:35-75` |
| Submit check-in scan | No JWT alone | No JWT alone | No JWT alone | No JWT alone | Active scoped/global key | `CheckinController.java:18-35`; `SecurityConfig.java:131` |
| Reports/export | No | No | Own event | All | No | `CheckinDashboardController.java:20-35`; `SecurityConfig.java:114-115` |

## Quan hệ role

- Account role là tập hợp, không mutual exclusive.
- Không hierarchy; `ADMIN` không tự nhận quyền qua role inheritance. Quyền được check riêng (`ADMIN`, `ORGANIZER`, `authenticated`) hoặc authority actor flags.
- `ADMIN+USER` tồn tại trong seed và trong WP01.
- `ORGANIZER+USER` hợp lệ theo data model/request nhưng chưa có record hiện tại trong WP01.

## Kích hoạt kiểm tra hiện có

| Kiểm tra | Implementation |
|---|---|
| JWT hợp lệ | Spring OAuth2 resource server với `roles` claim |
| Account hiện tại ACTIVE | Identity authority endpoint re-fetch; 403 nếu unavailable/locked |
| Email verified | `AuthenticatedUser.emailVerified()` dùng authority DB hoặc JWT fallback |
| Ownership | Owner email/organizer id trong use-case hoặc `EventAccessApplicationService` |
| Device | `X-Device-Key`, device status, event scope, revoked status |
| Provider VNPay | HMAC/signature checked in provider implementation; no account JWT |

Nguồn chính: `JwtAccessTokenIssuer.java:59-60`, `CurrentAuthorityController.java:42-52`, `CurrentAuthorityFilter.java:49-74`, `AuthenticatedUser.java:34-46`.

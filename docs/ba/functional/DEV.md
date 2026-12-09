# FSD — Device Management

**BA Baseline v2.0 — DECIDED_FOR_COURSE_SCOPE** · 09/12/2026. Quyết định nghiệp vụ do BA được người dùng ủy quyền; không phải phê duyệt khách hàng/giảng viên hay kết quả UAT. TO-BE là mục tiêu; AS-IS chỉ là bằng chứng.

Đặc tả dưới đây là hành vi mục tiêu. Existing interface là điểm audit; route mới được đánh dấu proposed. Không phải yêu cầu phải tạo màn hình hoặc bảng DB mới cho mọi FR.

## FEAT-CHK-01 — Đăng ký thiết bị

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-CHK-01 / US-CHK-01 |
| Actor / outcome | Organizer/Admin / BO-03 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Organizer gắn với sự kiện của mình; ADMIN có thể toàn cục |
| Input | label,eventId optional ADMIN only |
| Target behavior | Owner event/Admin cấp device ACTIVE và key high entropy một lần; store hash; organizer bắt buộc event; key không log; display/copy once. |
| Success postcondition | 201, key một lần, device scope A. |
| Failure guarantee | 403/404; không tạo device. |
| Interface audit lead | POST /api/checkin/devices |
| Policy IDs | PD-13, PD-15 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [RegisterDeviceApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/checkin/application/service/RegisterDeviceApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-CHK-01-01 / TC-CHK-01-01 | A quản lý event A | register device | 201, key một lần, device scope A. |
| AC-CHK-01-02 / TC-CHK-01-02 | Organizer thiếu eventId hoặc dùng event B | register | 403/404; không tạo device. |
| AC-CHK-01-03 / TC-CHK-01-03 | ADMIN tạo global device | register rồi GET list | global eventId null; key không xuất hiện lại. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-CHK-02 — Xem thiết bị

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-CHK-02 / US-CHK-02 |
| Actor / outcome | Organizer/Admin / BO-07 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Đúng quyền quản lý |
| Input | eventId query hoặc global ADMIN |
| Target behavior | List devices theo scope, fields status/label/event/timestamps, never key/hash; pagination nếu cần, không lộ scope khác. |
| Success postcondition | 2 records không có key/hash. |
| Failure guarantee | 403/404; không lộ devices. |
| Interface audit lead | GET /api/checkin/devices?eventId= |
| Policy IDs | PD-08, PD-15 |
| Applicable layers | BE, API, WEB, MOBILE, QA |
| Source candidate | [ListDevicesApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/checkin/application/service/ListDevicesApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-CHK-02-01 / TC-CHK-02-01 | A có2 devices | list event A | 2 records không có key/hash. |
| AC-CHK-02-02 / TC-CHK-02-02 | Organizer bỏ eventId hoặc event B | list | 403/404; không lộ devices. |
| AC-CHK-02-03 / TC-CHK-02-03 | ADMIN list global/all | GET | thiết bị global và scoped, không có raw key/hash. |

### Cross-layer acceptance obligations
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-CHK-03 — Thu hồi thiết bị

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-CHK-03 / US-CHK-03 |
| Actor / outcome | Organizer/Admin / BO-03 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Có quyền, thiết bị tồn tại |
| Input | deviceId,JWT |
| Target behavior | Owner event/Admin revoke vĩnh viễn; global admin only; audit; active key không thể accept sau commit; retry revoke an toàn. |
| Success postcondition | REVOKED; scan mới bằng key trả DEVICE_REVOKED. |
| Failure guarantee | 404; state không đổi. |
| Interface audit lead | PATCH /api/checkin/devices/{deviceId}/revoke |
| Policy IDs | PD-13 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [RevokeDeviceApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/checkin/application/service/RevokeDeviceApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-CHK-03-01 / TC-CHK-03-01 | Device ACTIVE thuộc A | A revoke | REVOKED; scan mới bằng key trả DEVICE_REVOKED. |
| AC-CHK-03-02 / TC-CHK-03-02 | B revoke device A | PATCH | 404; state không đổi. |
| AC-CHK-03-03 / TC-CHK-03-03 | Device offline có queue, đã revoked trước sync | sync | không ACCEPTED; kết quả lỗi ghi nhận, không xóa âm thầm. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

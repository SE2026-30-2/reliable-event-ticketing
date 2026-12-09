# FSD — Administration

**BA Baseline v2.0 — DECIDED_FOR_COURSE_SCOPE** · 09/12/2026. Quyết định nghiệp vụ do BA được người dùng ủy quyền; không phải phê duyệt khách hàng/giảng viên hay kết quả UAT. TO-BE là mục tiêu; AS-IS chỉ là bằng chứng.

Đặc tả dưới đây là hành vi mục tiêu. Existing interface là điểm audit; route mới được đánh dấu proposed. Không phải yêu cầu phải tạo màn hình hoặc bảng DB mới cho mọi FR.

## FEAT-IDN-10 — Tra cứu người dùng

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-IDN-10 / US-IDN-10 |
| Actor / outcome | ADMIN / BO-07 |
| Priority / origin | Should / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | JWT ADMIN |
| Input | page,size,userId tùy thao tác |
| Target behavior | ADMIN đọc danh sách/chi tiết; mặc định page0,size20,max100; không trả credential; quản trị phải có role hiện hành. |
| Success postcondition | 20 và 1, không trùng; detail đúng ID. |
| Failure guarantee | 403; không lộ dữ liệu. |
| Interface audit lead | GET /api/user/admin/users; GET /api/user/admin/users/{id} |
| Policy IDs | PD-08, PD-18 |
| Applicable layers | BE, API, WEB, MOBILE, QA |
| Source candidate | [AdminUserApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/identity-service/src/main/java/com/ticketing/identity/application/service/AdminUserApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-IDN-10-01 / TC-IDN-10-01 | ADMIN ACTIVE, có 21 users | list page0 size20 rồi page1 | 20 và 1, không trùng; detail đúng ID. |
| AC-IDN-10-02 / TC-IDN-10-02 | USER hoặc ORGANIZER | list/detail admin | 403; không lộ dữ liệu. |
| AC-IDN-10-03 / TC-IDN-10-03 | ADMIN yêu cầu UUID sai hoặc ID không có | detail | 400 hoặc 404 tương ứng; không tạo user. |

### Cross-layer acceptance obligations
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-IDN-11 — Thay đổi role

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-IDN-11 / US-IDN-11 |
| Actor / outcome | ADMIN / BO-07 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Role thuộc USER/ADMIN/ORGANIZER, danh sách không rỗng |
| Input | userId,roles[] không rỗng, chỉ USER/ADMIN/ORGANIZER |
| Target behavior | Thay role có audit actor/target/before/after; không loại ADMIN ACTIVE cuối; token mới phản ánh role; token cũ không cho quyền quản trị đã thu. |
| Success postcondition | roles mới có ORGANIZER; B được tạo event. |
| Failure guarantee | 403 nếu thiếu role; 400 nếu role lạ; không thay role. |
| Interface audit lead | PATCH /api/user/admin/users/{id}/roles |
| Policy IDs | PD-08 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [AdminUserApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/identity-service/src/main/java/com/ticketing/identity/application/service/AdminUserApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-IDN-11-01 / TC-IDN-11-01 | ADMIN cấp ORGANIZER cho B | update và B refresh | roles mới có ORGANIZER; B được tạo event. |
| AC-IDN-11-02 / TC-IDN-11-02 | USER tự cấp ADMIN hoặc role lạ | PATCH | 403 nếu thiếu role; 400 nếu role lạ; không thay role. |
| AC-IDN-11-03 / TC-IDN-11-03 | Chỉ còn một ADMIN ACTIVE | thu ADMIN hoặc dùng token cũ sau khi thu role ở tài khoản khác | last admin bị 409; token mất quyền không được ghi/đọc quản trị. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-IDN-12 — Khóa hoặc mở khóa tài khoản

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-IDN-12 / US-IDN-12 |
| Actor / outcome | ADMIN / BO-07 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | JWT ADMIN, user tồn tại |
| Input | userId,status ACTIVE/LOCKED |
| Target behavior | ADMIN khóa/mở; audit; khóa thu hồi refresh và chặn thao tác nhạy cảm, không xóa dữ liệu/vé; bảo vệ ADMIN cuối. |
| Success postcondition | LOCKED chặn login/refresh; ACTIVE cho login hợp lệ. |
| Failure guarantee | 403; không đổi trạng thái. |
| Interface audit lead | PATCH /api/user/admin/users/{id}/status |
| Policy IDs | PD-08 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [AdminUserApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/identity-service/src/main/java/com/ticketing/identity/application/service/AdminUserApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-IDN-12-01 / TC-IDN-12-01 | ADMIN khóa B ACTIVE rồi mở | PATCH hai lần | LOCKED chặn login/refresh; ACTIVE cho login hợp lệ. |
| AC-IDN-12-02 / TC-IDN-12-02 | ORGANIZER khóa người khác | PATCH | 403; không đổi trạng thái. |
| AC-IDN-12-03 / TC-IDN-12-03 | B giữ access token trước khi khóa | thực hiện reserve/management sau lock | từ chối, không phát sinh thay đổi; ADMIN cuối không thể khóa. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-PAY-09 — Tra cứu payment

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-PAY-09 / US-PAY-09 |
| Actor / outcome | ADMIN / BO-06 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Có quyền ADMIN |
| Input | paymentRequestId hoặc reservationId UUID, ADMIN |
| Target behavior | Tra mọi provider, read-only; không gọi VNPay; hiển thị reason, timestamps và số tiền; quyền admin hiện hành. |
| Success postcondition | trả record đúng, không đổi state. |
| Failure guarantee | 403; không lộ payment. |
| Interface audit lead | GET /api/admin/payments/{paymentRequestId}; GET /api/admin/payments/by-reservation/{reservationId} |
| Policy IDs | PD-08, PD-12 |
| Applicable layers | BE, API, WEB, MOBILE, QA |
| Source candidate | [GetAdminPaymentApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/payment/application/service/GetAdminPaymentApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-PAY-09-01 / TC-PAY-09-01 | ADMIN có ID payment FREE/MOCK/VNPAY | lookup | trả record đúng, không đổi state. |
| AC-PAY-09-02 / TC-PAY-09-02 | ORGANIZER hoặc USER | lookup | 403; không lộ payment. |
| AC-PAY-09-03 / TC-PAY-09-03 | UUID sai hoặc không có ID | lookup | 400 hoặc404; không call provider. |

### Cross-layer acceptance obligations
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

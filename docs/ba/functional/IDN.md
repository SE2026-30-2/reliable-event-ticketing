# FSD — Identity & Account

**BA Baseline v2.0 — DECIDED_FOR_COURSE_SCOPE** · 09/12/2026. Quyết định nghiệp vụ do BA được người dùng ủy quyền; không phải phê duyệt khách hàng/giảng viên hay kết quả UAT. TO-BE là mục tiêu; AS-IS chỉ là bằng chứng.

Đặc tả dưới đây là hành vi mục tiêu. Existing interface là điểm audit; route mới được đánh dấu proposed. Không phải yêu cầu phải tạo màn hình hoặc bảng DB mới cho mọi FR.

## FEAT-IDN-01 — Đăng ký tài khoản USER

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-IDN-01 / US-IDN-01 |
| Actor / outcome | Khách / BO-07 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Email chưa đăng ký, dữ liệu hợp lệ |
| Input | email,password,fullName bắt buộc; không nhận role từ client |
| Target behavior | Chuẩn hóa email; kiểm tra trùng; tạo USER ACTIVE chưa xác minh; gửi yêu cầu email xác minh; không trả password/hash. |
| Success postcondition | 201; một user ACTIVE role USER, emailVerified=false; có yêu cầu xác minh. |
| Failure guarantee | 409; không có user thứ hai. |
| Interface audit lead | POST /api/user/register |
| Policy IDs | PD-08, PD-18 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [UserApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/identity-service/src/main/java/com/ticketing/identity/application/service/UserApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-IDN-01-01 / TC-IDN-01-01 | Email mới a@example.test, mật khẩu 8 ký tự hợp lệ và tên không rỗng | đăng ký | 201; một user ACTIVE role USER, emailVerified=false; có yêu cầu xác minh. |
| AC-IDN-01-02 / TC-IDN-01-02 | Email a@example.test đã tồn tại | đăng ký với A@example.test | 409; không có user thứ hai. |
| AC-IDN-01-03 / TC-IDN-01-03 | Email mới, password 7 ký tự hoặc fullName rỗng | đăng ký từng dữ liệu | 400; không tạo user; role ADMIN gửi kèm không được cấp. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-IDN-02 — Đăng nhập

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-IDN-02 / US-IDN-02 |
| Actor / outcome | User / BO-07 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Tài khoản hợp lệ |
| Input | email,password |
| Target behavior | Xác thực email chuẩn hóa; cấp access/refresh với claim hiện hành; sai mật khẩu ghi thất bại; 5 sai liên tiếp khóa; thành công reset bộ đếm. |
| Success postcondition | 200 có Bearer access, refresh; exp mặc định 900s; claim email_verified=true. |
| Failure guarantee | 401, không có token. |
| Interface audit lead | POST /api/user/login |
| Policy IDs | PD-08 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [UserApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/identity-service/src/main/java/com/ticketing/identity/application/service/UserApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-IDN-02-01 / TC-IDN-02-01 | User ACTIVE đã xác minh, mật khẩu đúng | login | 200 có Bearer access, refresh; exp mặc định 900s; claim email_verified=true. |
| AC-IDN-02-02 / TC-IDN-02-02 | User ACTIVE, mật khẩu sai | login | 401, không có token. |
| AC-IDN-02-03 / TC-IDN-02-03 | User sai mật khẩu 5 lần liên tiếp | login đúng mật khẩu sau đó | 423 LOCKED; không cấp token mới. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-IDN-03 — Làm mới phiên

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-IDN-03 / US-IDN-03 |
| Actor / outcome | User / BO-07 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Refresh token hợp lệ |
| Input | refreshToken |
| Target behavior | Kiểm tra hạn/thu hồi/account ACTIVE; rotate nguyên tử, cấp claim mới, token cũ hết hiệu lực; không giữ token thô trong log. |
| Success postcondition | cặp token mới mang role mới; token cũ không dùng lại. |
| Failure guarantee | 401; không cấp token. |
| Interface audit lead | POST /api/user/refresh |
| Policy IDs | PD-08 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [UserApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/identity-service/src/main/java/com/ticketing/identity/application/service/UserApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-IDN-03-01 / TC-IDN-03-01 | Refresh hợp lệ, role vừa đổi | refresh | cặp token mới mang role mới; token cũ không dùng lại. |
| AC-IDN-03-02 / TC-IDN-03-02 | Refresh hết hạn hoặc revoked | refresh | 401; không cấp token. |
| AC-IDN-03-03 / TC-IDN-03-03 | Một token dùng đồng thời hai request | refresh qua barrier | tối đa một cặp token mới hợp lệ; token cũ không tái sử dụng. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-IDN-04 — Đăng xuất

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-IDN-04 / US-IDN-04 |
| Actor / outcome | User / BO-07 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Có refresh token |
| Input | refreshToken hiện hành |
| Target behavior | Thu hồi refresh; client xóa session và dữ liệu nhạy cảm cục bộ; logout không hứa vô hiệu access đã cấp trước exp; retry logout an toàn. |
| Success postcondition | 204; client về trạng thái khách, refresh token không dùng được. |
| Failure guarantee | không cấp token; không tạo phiên mới. |
| Interface audit lead | POST /api/user/logout |
| Policy IDs | PD-08 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [UserApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/identity-service/src/main/java/com/ticketing/identity/application/service/UserApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-IDN-04-01 / TC-IDN-04-01 | User đăng nhập | logout | 204; client về trạng thái khách, refresh token không dùng được. |
| AC-IDN-04-02 / TC-IDN-04-02 | Refresh đã revoked | gọi refresh | không cấp token; không tạo phiên mới. |
| AC-IDN-04-03 / TC-IDN-04-03 | Gửi logout hai lần cùng token | thực hiện | không tạo token mới và không lỗi gây kẹt UI; phiên vẫn kết thúc. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-IDN-05 — Xác minh email

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-IDN-05 / US-IDN-05 |
| Actor / outcome | User / BO-07 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Có token xác minh hợp lệ |
| Input | token xác minh dùng một lần |
| Target behavior | Kiểm tra token/hash/hạn; đánh dấu email verified; token đã dùng không tái tạo quyền; refresh/login để cập nhật claim. |
| Success postcondition | 204; emailVerified=true; token mới có claim true. |
| Failure guarantee | 400; trạng thái không đổi. |
| Interface audit lead | POST /api/user/email/verify |
| Policy IDs | PD-08 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [UserApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/identity-service/src/main/java/com/ticketing/identity/application/service/UserApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-IDN-05-01 / TC-IDN-05-01 | User chưa xác minh, token hợp lệ | verify | 204; emailVerified=true; token mới có claim true. |
| AC-IDN-05-02 / TC-IDN-05-02 | Token sai hoặc hết hạn | verify | 400; trạng thái không đổi. |
| AC-IDN-05-03 / TC-IDN-05-03 | Token đã dùng thành công | gửi lại | không cấp quyền mới; user vẫn verified, không tạo token khác. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-IDN-06 — Gửi lại email xác minh

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-IDN-06 / US-IDN-06 |
| Actor / outcome | User / BO-07 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Có JWT |
| Input | JWT; không nhận email người khác |
| Target behavior | Yêu cầu email xác minh theo chủ JWT, tối đa 5 request/60s/IP mặc định nhóm auth; người đã verified không cần gửi lại. |
| Success postcondition | 204; yêu cầu email cho chính user. |
| Failure guarantee | 401; không gửi email. |
| Interface audit lead | POST /api/user/email/verify/resend |
| Policy IDs | PD-08 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [UserApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/identity-service/src/main/java/com/ticketing/identity/application/service/UserApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-IDN-06-01 / TC-IDN-06-01 | User chưa verified | resend | 204; yêu cầu email cho chính user. |
| AC-IDN-06-02 / TC-IDN-06-02 | Anonymous | resend | 401; không gửi email. |
| AC-IDN-06-03 / TC-IDN-06-03 | Cùng IP thực hiện lần thứ 6 trong 60s | resend | 429; không tạo yêu cầu gửi mới cho lần bị từ chối. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-IDN-07 — Yêu cầu đặt lại mật khẩu

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-IDN-07 / US-IDN-07 |
| Actor / outcome | Khách / BO-07 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Nhập email |
| Input | email |
| Target behavior | Phản hồi 204 cho email hợp lệ tồn tại/không tồn tại; chỉ tài khoản có thật nhận reset token; rate limit; UI thông báo trung tính. |
| Success postcondition | 204; tạo yêu cầu reset một lần cho request hợp lệ. |
| Failure guarantee | 204 cùng kiểu phản hồi; không tạo tài khoản/token. |
| Interface audit lead | POST /api/user/password/forgot |
| Policy IDs | PD-08, PD-18 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [UserApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/identity-service/src/main/java/com/ticketing/identity/application/service/UserApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-IDN-07-01 / TC-IDN-07-01 | Email tài khoản tồn tại | forgot password | 204; tạo yêu cầu reset một lần cho request hợp lệ. |
| AC-IDN-07-02 / TC-IDN-07-02 | Email hợp lệ không tồn tại | forgot password | 204 cùng kiểu phản hồi; không tạo tài khoản/token. |
| AC-IDN-07-03 / TC-IDN-07-03 | Email sai định dạng | forgot password | 400; lần thứ 6/60s/IP với email hợp lệ trả 429. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-IDN-08 — Đặt lại mật khẩu

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-IDN-08 / US-IDN-08 |
| Actor / outcome | Khách / BO-07 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Token reset hợp lệ |
| Input | token,newPassword 8..128 |
| Target behavior | Token dùng một lần; đổi password, mở khóa, reset failed attempts, thu hồi toàn bộ refresh; không trả secret. |
| Success postcondition | 204; login password mới thành công; refresh cũ bị từ chối. |
| Failure guarantee | 400; password và trạng thái không đổi. |
| Interface audit lead | POST /api/user/password/reset |
| Policy IDs | PD-08, PD-18 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [UserApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/identity-service/src/main/java/com/ticketing/identity/application/service/UserApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-IDN-08-01 / TC-IDN-08-01 | LOCKED user có token hợp lệ | reset password | 204; login password mới thành công; refresh cũ bị từ chối. |
| AC-IDN-08-02 / TC-IDN-08-02 | Token hết hạn hoặc newPassword 7 ký tự | reset | 400; password và trạng thái không đổi. |
| AC-IDN-08-03 / TC-IDN-08-03 | Token đã sử dụng | reset lần hai với password khác | không thay đổi password lần thứ hai. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-IDN-09 — Xem hồ sơ của mình

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-IDN-09 / US-IDN-09 |
| Actor / outcome | User / BO-07 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | JWT hợp lệ |
| Input | JWT |
| Target behavior | Đọc hồ sơ theo sub, không theo email client; không trả password/hash/token; không có edit profile trong release. |
| Success postcondition | chỉ hồ sơ A gồm id,email,fullName,roles,status,emailVerified. |
| Failure guarantee | 401; không trả hồ sơ. |
| Interface audit lead | GET /api/user/me |
| Policy IDs | PD-08, PD-09 |
| Applicable layers | BE, API, WEB, MOBILE, QA |
| Source candidate | [UserApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/identity-service/src/main/java/com/ticketing/identity/application/service/UserApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-IDN-09-01 / TC-IDN-09-01 | User A có JWT | GET me | chỉ hồ sơ A gồm id,email,fullName,roles,status,emailVerified. |
| AC-IDN-09-02 / TC-IDN-09-02 | Thiếu JWT hoặc token hết hạn | GET me | 401; không trả hồ sơ. |
| AC-IDN-09-03 / TC-IDN-09-03 | User A thêm email B vào query | GET me | vẫn chỉ A hoặc reject input, không lộ B. |

### Cross-layer acceptance obligations
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

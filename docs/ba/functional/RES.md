# FSD — Reservation

**BA Baseline v2.0 — DECIDED_FOR_COURSE_SCOPE** · 09/12/2026. Quyết định nghiệp vụ do BA được người dùng ủy quyền; không phải phê duyệt khách hàng/giảng viên hay kết quả UAT. TO-BE là mục tiêu; AS-IS chỉ là bằng chứng.

Đặc tả dưới đây là hành vi mục tiêu. Existing interface là điểm audit; route mới được đánh dấu proposed. Không phải yêu cầu phải tạo màn hình hoặc bảng DB mới cho mọi FR.

## FEAT-RES-01 — Đặt chỗ vé

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-RES-01 / US-RES-01 |
| Actor / outcome | Buyer / BO-01 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Email xác minh theo mặc định; sự kiện mở bán |
| Input | ticketTypeId,quantity,holderName,holderEmail,couponCode tùy chọn |
| Target behavior | Kiểm tra JWT ACTIVE verified, event bán được, cap, quota, waitlist, coupon; owner=sub không tin body; tạo reservation UUID, ticketCount=qty×bundle; chốt giá; tăng reserved/coupon cùng giao dịch; trả expiresAt, tickets RESERVED không QR. |
| Success postcondition | 201; 4 vé RESERVED, remaining1, giá snapshot; expiresAt=now+10min. |
| Failure guarantee | 403 hoặc 409; không đổi quota. |
| Interface audit lead | POST /api/ticket-types/{ticketTypeId}/reservations |
| Policy IDs | PD-01, PD-02, PD-07, PD-08, PD-11, PD-16 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [ReserveTicketApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/catalog/application/service/ReserveTicketApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-RES-01-01 / TC-RES-01-01 | Quota5, bundle2, buyer verified, quantity2 | reserve | 201; 4 vé RESERVED, remaining1, giá snapshot; expiresAt=now+10min. |
| AC-RES-01-02 / TC-RES-01-02 | Email chưa verified hoặc event ngoài lịch | reserve riêng | 403 hoặc 409; không đổi quota. |
| AC-RES-01-03 / TC-RES-01-03 | Bundle2, quota còn1 hoặc invalid coupon | reserve | 409 hoặc 400; không tạo vé/coupon redemption; body ownerEmail B không đổi owner. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-RES-02 — Bảo vệ quota khi đặt đồng thời

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-RES-02 / US-RES-02 |
| Actor / outcome | Buyer / BO-01 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Hai người mua tranh vé cuối |
| Input | Hai hoặc nhiều reserve cùng type |
| Target behavior | Bảo vệ issued+reserved<=quota ở persistence; request thất bại rollback toàn bộ, không dựa vào check UI; không dùng cache làm quyết định cuối. |
| Success postcondition | đúng một 201, một 409; remaining0. |
| Failure guarantee | 409; không có vé mới. |
| Interface audit lead | POST /api/ticket-types/{ticketTypeId}/reservations |
| Policy IDs | PD-01, PD-16 |
| Applicable layers | DB, BE, API, QA |
| Source candidate | [ReserveTicketApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/catalog/application/service/ReserveTicketApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-RES-02-01 / TC-RES-02-01 | Quota còn1, hai buyer khác nhau | reserve 1 cùng barrier | đúng một 201, một 409; remaining0. |
| AC-RES-02-02 / TC-RES-02-02 | Quota0 | reserve | 409; không có vé mới. |
| AC-RES-02-03 / TC-RES-02-03 | 60 task tranh 10 vé, mỗi task 1 và buyer đủ cap | chạy đồng thời | tối đa 10 success, tổng counters không vượt quota, không 5xx ngoài lỗi có chủ đích. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-RES-03 — Hủy giữ chỗ hết hạn

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-RES-03 / US-RES-03 |
| Actor / outcome | Hệ thống / BO-01 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | RESERVED quá hạn và không có payment PENDING/COMPLETED |
| Input | server clock, reservation/payment state |
| Target behavior | Tại expiresAt trở đi, nếu không có payment bảo vệ thì CANCELLED và release đúng một lần; PENDING/COMPLETED giữ; job retry an toàn; waitlist được xét. |
| Success postcondition | CANCELLED; reserved giảm1, coupon trả nếu có. |
| Failure guarantee | không giải phóng hoặc hủy chỉ vì TTL. |
| Interface audit lead | Scheduled expiration |
| Policy IDs | PD-02, PD-07, PD-16 |
| Applicable layers | DB, BE, QA |
| Source candidate | [ExpireReservationsJob.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/catalog/infrastructure/scheduling/ExpireReservationsJob.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-RES-03-01 / TC-RES-03-01 | Hold 1 không payment, expiresAt=now | chạy expiry | CANCELLED; reserved giảm1, coupon trả nếu có. |
| AC-RES-03-02 / TC-RES-03-02 | Hold quá hạn có PENDING/COMPLETED | chạy expiry | không giải phóng hoặc hủy chỉ vì TTL. |
| AC-RES-03-03 / TC-RES-03-03 | Job chạy 2 lần cùng hold | expiry | release quota/coupon đúng một lần; không negative count. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-RES-04 — Giới hạn giữ chỗ

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-RES-04 / US-RES-04 |
| Actor / outcome | Buyer / BO-01 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Mặc định tối đa 10 vé RESERVED mỗi tài khoản |
| Input | owner, tổng active reserved vật lý và quantity×bundleSize |
| Target behavior | Cap mặc định 10 toàn tài khoản, bao gồm offer và hold chưa release; kiểm tra đồng thời giữa các type; rate limit 10/60s/IP; trả 429 kèm thông báo phù hợp. |
| Success postcondition | 201; tổng10. |
| Failure guarantee | 429; không tăng count. |
| Interface audit lead | POST /api/ticket-types/{ticketTypeId}/reservations |
| Policy IDs | PD-01, PD-07 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [ReserveTicketApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/catalog/application/service/ReserveTicketApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-RES-04-01 / TC-RES-04-01 | Owner có9 hold, reserve1 còn quota | gửi | 201; tổng10. |
| AC-RES-04-02 / TC-RES-04-02 | Owner có10 hold, reserve1 | gửi | 429; không tăng count. |
| AC-RES-04-03 / TC-RES-04-03 | Owner có9, 2 request đồng thời mỗi type1 | gửi qua barrier | tối đa một thành công; tổng<=10; lần 11/IP/60s cũng 429. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-RES-05 — Người mua hủy giữ chỗ

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-RES-05 / US-RES-05 |
| Actor / outcome | Buyer / BO-01 |
| Priority / origin | Must / NEW_BA_DECISION |
| Precondition | Chủ reservation; chưa có payment bảo vệ |
| Input | reservationId,owner JWT; cancel action |
| Target behavior | Owner hủy khi chưa payment hoặc verified FAILED; atomically lock/decision với payment creation; release quota/coupon, mark tickets CANCELLED; retry idempotent; UI chỉ hiện action eligible. |
| Success postcondition | CANCELLED, quota/coupon release đúng1. |
| Failure guarantee | 409/404, không giải phóng. |
| Interface audit lead | Proposed cancel reservation command; route do thiết kế contract quyết định |
| Policy IDs | PD-02, PD-13, PD-16 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [CancelReservationApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/catalog/application/service/CancelReservationApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-RES-05-01 / TC-RES-05-01 | Hold RESERVED chưa pay, coupon used | cancel | CANCELLED, quota/coupon release đúng1. |
| AC-RES-05-02 / TC-RES-05-02 | Hold PENDING/COMPLETED hoặc owner khác | cancel | 409/404, không giải phóng. |
| AC-RES-05-03 / TC-RES-05-03 | Create payment và cancel cùng hold | barrier | nếu payment thắng giữ hold; nếu cancel thắng không tạo payment; không mất tiền/quota. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

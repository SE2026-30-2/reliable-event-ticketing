# FSD — Payment

**BA Baseline v2.0 — DECIDED_FOR_COURSE_SCOPE** · 09/12/2026. Quyết định nghiệp vụ do BA được người dùng ủy quyền; không phải phê duyệt khách hàng/giảng viên hay kết quả UAT. TO-BE là mục tiêu; AS-IS chỉ là bằng chứng.

Đặc tả dưới đây là hành vi mục tiêu. Existing interface là điểm audit; route mới được đánh dấu proposed. Không phải yêu cầu phải tạo màn hình hoặc bảng DB mới cho mọi FR.

## FEAT-PAY-01 — Tạo payment request

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-PAY-01 / US-PAY-01 |
| Actor / outcome | Buyer / BO-02 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Chủ reservation còn hiệu lực |
| Input | reservationId; forceOutcome chỉ mock dev; bỏ qua amount client |
| Target behavior | Xác thực owner ACTIVE verified; replay theo PAY-02 trước tạo mới; chỉ hold chưa hết hạn/event không hủy; tính tổng từ snapshot; FREE/MOCK/VNPAY theo cấu hình; VNPay signed URL; không phát hành trước xác nhận. |
| Success postcondition | 201 PENDING, amount đúng snapshot, txnRef/paymentUrl, vé chưa QR. |
| Failure guarantee | 404 hoặc 409; không charge. |
| Interface audit lead | POST /api/payment/requests |
| Policy IDs | PD-02, PD-03, PD-08, PD-13, PD-16 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [CreatePaymentRequestApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/payment/application/service/CreatePaymentRequestApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-PAY-01-01 / TC-PAY-01-01 | Hold tổng5000000, VNPay mode | create | 201 PENDING, amount đúng snapshot, txnRef/paymentUrl, vé chưa QR. |
| AC-PAY-01-02 / TC-PAY-01-02 | Buyer B gửi reservation A hoặc hold hết hạn | create | 404 hoặc 409; không charge. |
| AC-PAY-01-03 / TC-PAY-01-03 | Client gửi amountCents=1; reservation total5000000 | create | amount vẫn5000000; forceOutcome trong VNPay/ngoài demo 400. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-PAY-02 — Lặp yêu cầu thanh toán

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-PAY-02 / US-PAY-02 |
| Actor / outcome | Buyer / BO-02 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Payment request đã có |
| Input | reservationId cùng owner |
| Target behavior | Replay trả payment hiện tại; cùng pending VNPay dùng cùng txnRef và link hiệu lực; terminal trả status; authorization trước replay; chỉ một settlement/event logic. |
| Success postcondition | cùng paymentRequestId/amount/txnRef; không tạo charge mới. |
| Failure guarantee | 404; không lộ payment. |
| Interface audit lead | POST /api/payment/requests |
| Policy IDs | PD-13 |
| Applicable layers | DB, BE, API, QA |
| Source candidate | [CreatePaymentRequestApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/payment/application/service/CreatePaymentRequestApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-PAY-02-01 / TC-PAY-02-01 | Payment đã tồn tại cho A | A create lại | cùng paymentRequestId/amount/txnRef; không tạo charge mới. |
| AC-PAY-02-02 / TC-PAY-02-02 | B biết reservation A có payment | create replay | 404; không lộ payment. |
| AC-PAY-02-03 / TC-PAY-02-03 | Hai request cùng reservation mới | gửi đồng thời | một payment row và một giao dịch logic; không nhân đôi event settlement. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-PAY-03 — Xem trạng thái payment

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-PAY-03 / US-PAY-03 |
| Actor / outcome | Buyer / BO-02 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Chủ reservation |
| Input | reservationId,JWT |
| Target behavior | Owner tra payment; TO-BE đọc mọi provider FREE/MOCK/VNPAY đã lưu, không phụ thuộc mode hiện tại; hiển thị PENDING/COMPLETED/FAILED/REFUND_REQUIRED/REFUNDED và issuance pending riêng; no provider side effect. |
| Success postcondition | trả đúng payment của A, không thay đổi tiền/state. |
| Failure guarantee | 404; không lộ dữ liệu. |
| Interface audit lead | GET /api/payment/requests/by-reservation/{reservationId} |
| Policy IDs | PD-13, PD-17 |
| Applicable layers | BE, API, WEB, MOBILE, QA |
| Source candidate | [GetReservationPaymentApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/catalog/application/service/GetReservationPaymentApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-PAY-03-01 / TC-PAY-03-01 | A có MOCK hoặc VNPay payment đã lưu | GET trạng thái | trả đúng payment của A, không thay đổi tiền/state. |
| AC-PAY-03-02 / TC-PAY-03-02 | B đọc reservation A | GET | 404; không lộ dữ liệu. |
| AC-PAY-03-03 / TC-PAY-03-03 | Payment COMPLETED nhưng vé chưa ISSUED | mở checkout/result | hiển thị đã trả, đang phát hành; không có nút trả lại lần hai. |

### Cross-layer acceptance obligations
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-PAY-04 — Xác nhận IPN

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-PAY-04 / US-PAY-04 |
| Actor / outcome | VNPay / BO-02 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Chữ ký và số tiền hợp lệ |
| Input | VNPay callback: txnRef,amount,response/status,signature theo contract |
| Target behavior | Xác thực chữ ký, txnRef, amount; chỉ success khi cả responseCode và transactionStatus=00; settlement có durable transaction/outbox; business RspCode 00/01/02/04/97; persistence lỗi non-2xx, không báo success; duplicate không nhân event. |
| Success postcondition | 200 RspCode00; COMPLETED, một settlement event. |
| Failure guarantee | RspCode97 hoặc04; không đổi payment/vé. |
| Interface audit lead | GET /api/payment/vnpay/ipn |
| Policy IDs | PD-13, PD-17 |
| Applicable layers | DB, BE, API, QA |
| Source candidate | [OnlinePaymentApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/payment/application/service/OnlinePaymentApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-PAY-04-01 / TC-PAY-04-01 | PENDING và IPN hợp lệ amount đúng, hai code00 | callback | 200 RspCode00; COMPLETED, một settlement event. |
| AC-PAY-04-02 / TC-PAY-04-02 | IPN sai signature hoặc amount | callback | RspCode97 hoặc04; không đổi payment/vé. |
| AC-PAY-04-03 / TC-PAY-04-03 | IPN hợp lệ nhưng DB/outbox ghi lỗi | callback | non-2xx; rollback; retry sau phục hồi xử lý đúng một lần logic. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-PAY-05 — Đồng bộ kết quả từ VNPay

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-PAY-05 / US-PAY-05 |
| Actor / outcome | Buyer / BO-02 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Có txnRef và quyền tương ứng |
| Input | txnRef,JWT; browser return params không đáng tin |
| Target behavior | Owner yêu cầu server querydr; chỉ kết quả provider verified đổi state; transient transport/5xx tối đa 3 attempts, budget query 1.2s theo VT-048; không retry lỗi 4xx/business/signature/refund; persistence lỗi propagate. |
| Success postcondition | COMPLETED; 2 query, một event. |
| Failure guarantee | không phát hành; giữ trạng thái chưa xác định, không coi success. |
| Interface audit lead | POST /api/payment/vnpay/sync/{txnRef} |
| Policy IDs | PD-13, PD-17 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [OnlinePaymentApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/payment/application/service/OnlinePaymentApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-PAY-05-01 / TC-PAY-05-01 | PENDING, fake provider verified success sau 1 HTTP503 | sync | COMPLETED; 2 query, một event. |
| AC-PAY-05-02 / TC-PAY-05-02 | Query timeout hết budget hoặc signature sai | sync | không phát hành; giữ trạng thái chưa xác định, không coi success. |
| AC-PAY-05-03 / TC-PAY-05-03 | IPN và sync cùng verified success | chạy đồng thời | một transition/event; persistence failure không báo thành công. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-PAY-06 — Đối soát payment pending

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-PAY-06 / US-PAY-06 |
| Actor / outcome | Hệ thống / BO-02 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Payment PENDING đủ điều kiện đối soát |
| Input | pending payments, provider results, clock |
| Target behavior | Đối soát 60s; PENDING quá90s hoặc hết hạn; nếu provider không rõ giữ trạng thái, alert sau 5 phút; kiểm tra late collection 30 phút đầu sau đóng do expiry và cho ADMIN xử lý ngoại lệ sau đó; không tự biến timeout thành FAILED. |
| Success postcondition | COMPLETED, phát hành theo TKT-01. |
| Failure guarantee | PENDING, hold không release chỉ vì timeout. |
| Interface audit lead | Scheduled reconciliation |
| Policy IDs | PD-02, PD-03, PD-12, PD-17 |
| Applicable layers | DB, BE, QA |
| Source candidate | [PaymentReconciliationJob.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/payment/infrastructure/scheduling/PaymentReconciliationJob.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-PAY-06-01 / TC-PAY-06-01 | PENDING 91s provider verified success | job | COMPLETED, phát hành theo TKT-01. |
| AC-PAY-06-02 / TC-PAY-06-02 | Provider timeout/malformed/không xác minh | job | PENDING, hold không release chỉ vì timeout. |
| AC-PAY-06-03 / TC-PAY-06-03 | PENDING có xác nhận không thu tiền hoặc terminal failure | job | FAILED và cancel hold; nếu sau đó thu tiền verified chuyển PAY-10. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-PAY-08 — Xử lý đơn miễn phí

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-PAY-08 / US-PAY-08 |
| Actor / outcome | Hệ thống / BO-02 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Tổng giá bằng 0 |
| Input | reservationId totalCents=0 |
| Target behavior | Đơn FREE không gọi provider ngoài; COMPLETED và payment-completed như luồng chung; giữ ownership/idempotency. |
| Success postcondition | FREE COMPLETED, amount0, phát hành đúng vé. |
| Failure guarantee | không dùng FREE; đúng provider cấu hình. |
| Interface audit lead | POST /api/payment/requests |
| Policy IDs | PD-13, PD-16 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [CreatePaymentRequestApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/payment/application/service/CreatePaymentRequestApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-PAY-08-01 / TC-PAY-08-01 | Coupon100%, hold hợp lệ | create | FREE COMPLETED, amount0, phát hành đúng vé. |
| AC-PAY-08-02 / TC-PAY-08-02 | Total dương | create | không dùng FREE; đúng provider cấu hình. |
| AC-PAY-08-03 / TC-PAY-08-03 | Gọi FREE hai lần cùng reservation | create | một payment và không thêm vé/outbox logic trùng. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-PAY-10 — Thu tiền đến muộn và nghĩa vụ hoàn tiền

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-PAY-10 / US-PAY-10 |
| Actor / outcome | Hệ thống/Admin / BO-02 |
| Priority / origin | Must / NEW_BA_DECISION |
| Precondition | Verified collection sau FAILED/cancelled reservation/event |
| Input | verified provider collection, closed payment/reservation/event state |
| Target behavior | Nếu FAILED, canceled hold/event hoặc không còn khả năng fulfillment, ghi REFUND_REQUIRED và amount/reference; admin xử lý full refund, không phát hành; late collection event durable và dedup. |
| Success postcondition | REFUND_REQUIRED, vé không ISSUED, admin thấy record. |
| Failure guarantee | 97/04, không đổi state hoặc obligation. |
| Interface audit lead | Existing IPN/sync/reconciliation; admin lookup |
| Policy IDs | PD-03, PD-12, PD-13 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [OnlinePaymentApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/payment/application/service/OnlinePaymentApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-PAY-10-01 / TC-PAY-10-01 | FAILED payment bị hủy hold, provider verified success đúng tiền | IPN/sync | REFUND_REQUIRED, vé không ISSUED, admin thấy record. |
| AC-PAY-10-02 / TC-PAY-10-02 | Late callback sai signature/amount | receive | 97/04, không đổi state hoặc obligation. |
| AC-PAY-10-03 / TC-PAY-10-03 | Callback lặp và reconciliation đồng thời | process | một obligation, no duplicate refund; refund confirmed mới REFUNDED. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

# FSD — Offline Check-in

**BA Baseline v2.0 — DECIDED_FOR_COURSE_SCOPE** · 09/12/2026. Quyết định nghiệp vụ do BA được người dùng ủy quyền; không phải phê duyệt khách hàng/giảng viên hay kết quả UAT. TO-BE là mục tiêu; AS-IS chỉ là bằng chứng.

Đặc tả dưới đây là hành vi mục tiêu. Existing interface là điểm audit; route mới được đánh dấu proposed. Không phải yêu cầu phải tạo màn hình hoặc bảng DB mới cho mọi FR.

## FEAT-CHK-06 — Xác thực offline tạm thời

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-CHK-06 / US-CHK-06 |
| Actor / outcome | Staff / BO-04 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Đã có dữ liệu xác minh cục bộ |
| Input | cache public key, device/event context, qrPayload, local clock |
| Target behavior | Offline local verify signature/window/known revocation and local entries; queue durable trước hiển thị provisional; nếu cache thiếu/unknown key/cancel known thì không provisional pass; staff warning về risk. |
| Success postcondition | PROVISIONAL + queue persisted, hiển thị chưa được server xác nhận. |
| Failure guarantee | không cho vào tạm, ghi lỗi local; không giả ACCEPTED. |
| Interface audit lead | Client local queue |
| Policy IDs | PD-04, PD-05 |
| Applicable layers | WEB, MOBILE, QA |
| Source candidate | [business-flows.md](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/docs/business-flows.md) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-CHK-06-01 / TC-CHK-06-01 | Đã chuẩn bị cache/device, network off, QR hợp lệ | scan | PROVISIONAL + queue persisted, hiển thị chưa được server xác nhận. |
| AC-CHK-06-02 / TC-CHK-06-02 | Cache thiếu key hoặc QR sai signature | scan offline | không cho vào tạm, ghi lỗi local; không giả ACCEPTED. |
| AC-CHK-06-03 / TC-CHK-06-03 | Hai thiết bị offline cùng QR, đóng/mở app | scan và restart | mỗi queue còn giữ; có thể cả hai provisional, không claim global uniqueness. |

### Cross-layer acceptance obligations
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

## FEAT-CHK-07 — Đồng bộ hàng đợi

| Thuộc tính | Đặc tả |
| --- | --- |
| Requirement / Story | FR-CHK-07 / US-CHK-07 |
| Actor / outcome | Staff / BO-04 |
| Priority / origin | Must / RECONSTRUCTED_FROM_REPO_WITH_TARGET_RULES |
| Precondition | Kết nối trở lại |
| Input | queue items 1..500, original UUID/timestamp, X-Device-Key |
| Target behavior | Batch giữ thứ tự, outcome mỗi item; sync khi online; retry mục chưa ACK với UUID cũ; server adjudication by commit; hiển thị local→server conflict, không xóa trước ACK; >500 chia batch. |
| Success postcondition | 3 outcomes đúng thứ tự; mục đã ACK không gửi mới. |
| Failure guarantee | không thêm accepted; kết quả cũ cho same device. |
| Interface audit lead | POST /api/checkin/batch |
| Policy IDs | PD-04, PD-05, PD-13 |
| Applicable layers | DB, BE, API, WEB, MOBILE, QA |
| Source candidate | [SubmitCheckinApplicationService.java](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/backend/ticketing-platform/src/main/java/com/ticketing/checkin/application/service/SubmitCheckinApplicationService.java) |
| Implementation / verification | UNKNOWN / NOT_RUN |

### Acceptance scenarios
| AC / TC | Given | When | Then |
| --- | --- | --- | --- |
| AC-CHK-07-01 / TC-CHK-07-01 | Queue3 scan, mạng trở lại trong window | sync | 3 outcomes đúng thứ tự; mục đã ACK không gửi mới. |
| AC-CHK-07-02 / TC-CHK-07-02 | Mất response sau commit | retry cùng UUID | không thêm accepted; kết quả cũ cho same device. |
| AC-CHK-07-03 / TC-CHK-07-03 | Hai máy cùng offline scan vé N1, sync lần lượt; thêm case sync sau validUntil | sync | 1 ACCEPTED/1 DUPLICATE; late EXPIRED_WINDOW, queue giữ record kết quả. |

### Cross-layer acceptance obligations
- **DB**: Bảo toàn postcondition và rollback/unique/invariant nêu ở AC; không bắt buộc tạo bảng mới.
- **BE**: Thực thi target behavior và policy ở server; xác minh identity/ownership/state, không tin dữ liệu tự khai.
- **API**: Kiểm tra request/response và error semantics trong AC; giữ contract cũ nếu tương thích, delta có version/impact.
- **WEB**: Hiển thị action đúng quyền/trạng thái, input validation, loading/empty/error, không lặp thao tác; AC quan sát được.
- **MOBILE**: Cùng behavior Web/API; native offline/storage/camera/payment/share phải kiểm tra thật nếu áp dụng.
- **QA**: Thực thi các TC liên kết, lưu build SHA, fixture, actual, oracle và bằng chứng; chưa chạy.

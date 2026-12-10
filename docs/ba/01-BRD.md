# BA-01 — Business Requirements Document / Problem Brief

**BA Baseline v2.1.1 — DECIDED_FOR_COURSE_SCOPE** · 09/12/2026. Quyết định BA được ủy quyền, không phải xác nhận của khách hàng/giảng viên. Implementation UNKNOWN; acceptance NOT_RUN.

## Problem statement
Người mua vé, nhà tổ chức và nhân viên cổng cần một quy trình phân phối và kiểm soát quyền tham dự chính xác trong điều kiện quota hữu hạn, giao dịch chưa rõ kết quả hoặc mạng gián đoạn. Sai sót có thể làm mất quyền lợi, vượt sức chứa hoặc gây tranh chấp.

## Business context, evidence and outcomes
Đối tượng: workshop, hội thảo, chương trình âm nhạc, triển lãm, sự kiện cộng đồng/sinh viên với vé không gán ghế. Vấn đề được suy ra từ luồng nghiệp vụ, code đã khảo sát và lịch sử PR #34/#35/#42; không có phỏng vấn khách hàng hoặc số liệu thị trường mới. Các mục tiêu dưới đây là acceptance targets trong đồ án, không phải baseline đo thực tế. Công nghệ không nằm trong phát biểu bài toán.

| Problem | Business outcome | Target / evidence |
| --- | --- | --- |
| BP-01 — quota cạnh tranh | BO-01 — chính xác tồn vé | 0 oversell, cap toàn account qua CT-01/02 |
| BP-02 — thanh toán chậm, lặp, chưa phát hành | BO-02 — bảo vệ quyền lợi | 1 logical payment, no premature issuance/refund; CT-03/07/09 |
| BP-03 — QR sao chép, vô hiệu | BO-03 — hạn chế gian lận | accepted <= maxEntries, không nhận QR giả; CT-04/10/11 |
| BP-04 — mất mạng cổng | BO-04 — tiếp tục có kiểm soát | duy nhất một thiết bị được chỉ định online cho admission provisional mỗi event; queue không mất và server adjudication cuối; CT-05 |
| BP-05 — quản lý thủ công | BO-05 — quản lý sự kiện hiệu quả | organizer tạo, publish, quản lý, export theo UAT |
| BP-06 — thiếu truy vết | BO-06 — audit rõ | mọi fresh attempt có record, đối soát transaction; CT-12 |
| BP-07 — truy cập sai quyền | BO-07 — bảo vệ dữ liệu | 0 unauthorized data/mutation; CT-06 |
| BP-08 — quota và ưu đãi | BO-08 — phân phối hiệu quả | coupon/bundle/waitlist đúng invariant; UAT-09/10 |

## Scope & constraints
Full release: 70 FR, 12 NFR, 18 policy decisions. MVP critical chain gồm identity, event, inventory, payment, issuance, check-in, ownership, cancel/refund/recovery; các tính năng Should vẫn nằm trong full release. Chỉ mock/VNPay sandbox, synthetic data; không triển khai giao dịch thật. Hạ tầng, thời gian học kỳ, phụ thuộc external provider là constraints. Out of scope ở 17-Product-Scope.

## Biggest risk and evidence plan (Lecture 03 slide 22)
Giả định nguy hiểm nhất: hai thiết bị cùng được dùng làm authority admission khi offline. Một người có thể qua cổng vật lý hai lần dù server chỉ ghi một lượt. BA v2.1 chỉ cho phép một thiết bị event-scoped được Organizer/Admin chỉ định khi online; thiết bị khác và replacement chưa xác nhận authority cũ kết thúc chỉ hoạt động online. Local result vẫn PROVISIONAL; server adjudication cuối. Không tuyên bố bảo đảm uniqueness vật lý toàn cục khi partition. Nếu thiếu key/cache hoặc có known cancellation/revocation, staff yêu cầu online/manual exception không sửa audit.

## Success and approval
BA decides course policies; validation against actual users remains a planned study. Release success requires all in-scope acceptance criteria and risk-critical UAT, separate from BA readiness. See SRS/quality pack. No real revenue/gain metric is invented.

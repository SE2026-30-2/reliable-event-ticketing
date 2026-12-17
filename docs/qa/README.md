# Kiểm thử và QA

- [testing.md](testing.md): **cách chạy test hiện tại**.
- Các thư mục còn lại (`batch-*`, `centralized-audit`, `consolidation-*`) và `ROLE-PERMISSION-VERIFICATION-v2.1.1.md` là báo cáo, bằng chứng của từng đợt. Đó là hồ sơ lịch sử, không cập nhật theo code.

## Bằng chứng đã đổi chỗ (18/12/2026)

Thư mục `output/` ở gốc dự án không còn nữa. Các biên bản cũ vẫn ghi đường dẫn tại thời điểm lập; tra theo bảng sau:

| Đường dẫn cũ | Vị trí hiện tại |
|---|---|
| `output/system-audit/ba-v2.1/remediation/` | đã gỡ khỏi cây mã; xem trong [lịch sử git tại 038e6ac](https://github.com/SE2026-30-2/reliable-event-ticketing/tree/038e6ac/output/system-audit/ba-v2.1/remediation) |
| `output/evidence/vt-048/`, `output/pdf/` | [`docs/qa/vt-048/`](vt-048/) |
| `output/local-runtime/`, `output/dev-mail/`, `output/standard-dataset/` | `.local/runtime/`, `.local/dev-mail/`, `.local/standard-dataset/` (chỉ trên máy chạy, git bỏ qua) |
| `tools/scanner-lab/` | `scripts/scanner-lab/` |

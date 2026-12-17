# Tài liệu dự án

Vừa kéo code về để phát triển hoặc sửa lỗi: đọc [development.md](development.md).

## Bắt đầu ở đây

[Bản đồ dự án](PROJECT-MAP.md): đề bài → giải pháp → mã nguồn → kiểm thử.

## Tài liệu đang dùng (mô tả hệ thống hiện tại)

| Muốn biết | Đọc |
|---|---|
| Chạy, sửa code, tìm lỗi (cho thành viên mới) | [development.md](development.md) |
| Cài đặt, biến môi trường, xử lý sự cố | [setup.md](setup.md) |
| Thiết kế hệ thống (đọc từ đây) | [system/README.md](system/README.md) |
| Kiến trúc và triển khai | [system/overview.md](system/overview.md) |
| Cơ chế lõi | [system/design.md](system/design.md) |
| Bảo mật | [system/security.md](system/security.md) |
| Database và migration | [system/database.md](system/database.md) |
| Quy tắc nghiệp vụ | [system/business-flows.md](system/business-flows.md) |
| Ai được làm gì | [system/roles-permissions.md](system/roles-permissions.md) |
| API | [api/README.md](api/README.md) |
| Triển khai Development | [operations/dev-deployment.md](operations/dev-deployment.md) |
| Chuyển dữ liệu PostgreSQL cũ | [postgres-migration.md](postgres-migration.md) |
| Chạy test | [qa/testing.md](qa/testing.md) |

`setup.md` và `postgres-migration.md` nằm ngay trong `docs/` vì migration đã chạy và `AGENTS.md` trỏ tới đúng đường dẫn đó.

## Hồ sơ lịch sử (không cập nhật theo code)

| Thư mục | Nội dung |
|---|---|
| [ba/](ba/) | yêu cầu gốc của BA (nên làm gì), gói có khóa toàn vẹn, không thêm bớt file; hệ thống đang làm gì xem `system/` |
| [design/](design/) | thiết kế theo từng đợt, ghi lại quyết định tại thời điểm đó |
| [qa/](qa/) | báo cáo và bằng chứng kiểm thử (riêng `testing.md` là hướng dẫn đang dùng) |

## Quy ước

- Đổi API, schema, biến môi trường hay quyền thì sửa tài liệu trong cùng pull request.
- Không chép mật khẩu hay khóa thật vào tài liệu.
- Không ghi "đã kiểm thử" cho thứ chưa chạy.

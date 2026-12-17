<div align="center">

# 🎟️ EventHub — Reliable Event Ticketing

**Bán vé sự kiện và soát vé bằng QR, vẫn hoạt động khi mạng chập chờn.**

[![CI](https://github.com/SE2026-30-2/reliable-event-ticketing/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/SE2026-30-2/reliable-event-ticketing/actions/workflows/ci.yml)
[![Mobile CI](https://github.com/SE2026-30-2/reliable-event-ticketing/actions/workflows/mobile-ci.yml/badge.svg?branch=main)](https://github.com/SE2026-30-2/reliable-event-ticketing/actions/workflows/mobile-ci.yml)

Java 21 · Spring Boot 3.3 · React 19 · Expo · PostgreSQL 16 · Kafka · Docker

[Giới thiệu](#-giới-thiệu) · [Tính năng](#-tính-năng) · [Giao diện](#-giao-diện) · [Luồng hoạt động](#-luồng-hoạt-động) · [Kiến trúc](#️-kiến-trúc) · [Chạy nhanh](#-chạy-nhanh) · [Phát triển](#️-phát-triển) · [Tài liệu](#-tài-liệu)

</div>

---

## 📖 Giới thiệu

Ở cổng sự kiện, mạng thường yếu đúng lúc đông người nhất. Nếu soát vé phụ thuộc hoàn toàn vào mạng, hàng người sẽ đứng lại; nếu cho vào mà không kiểm tra, một ảnh chụp QR có thể dùng nhiều lần.

EventHub xử lý trọn vòng đời của một tấm vé, **tạo sự kiện → bán vé → phát QR → soát vé → đối soát và báo cáo**, với bốn yêu cầu:

| Bài toán | Cách hệ thống giải quyết |
|---|---|
| **Không bán quá số vé** | đặt chỗ khóa dòng quota trong database; ràng buộc `đã phát + đang giữ ≤ quota` |
| **Không dùng lại vé** | QR được ký số; mỗi lượt vào ghi nguyên tử theo từng vé, nhiều cổng quét cùng lúc vẫn không vượt số lượt |
| **Mạng chập chờn** | cổng quét offline cho kết quả tạm, lưu hàng đợi, đồng bộ sau; gửi lại không tạo lượt trùng |
| **Truy vết được** | sự kiện kiểm toán ghi cùng transaction nghiệp vụ, thu về một nơi và đối soát định kỳ |

> [!NOTE]
> Đồ án môn học. Thanh toán là **giả lập** (MOCK/FREE); VNPay có sẵn trong code nhưng tắt. Cấu hình trong repo dành cho máy phát triển, **chưa phải production**.

## ✨ Tính năng

### 👤 Khách và người mua

- **Tìm sự kiện** theo tên, địa điểm, thể loại; xem chi tiết và loại vé mà không cần đăng nhập.
- **Tài khoản:** đăng ký, xác minh email, quên và đặt lại mật khẩu, hồ sơ cá nhân.
- **Mua vé:** báo giá trước khi đặt, mã giảm giá, gói vé nhóm, giữ chỗ khoảng 10 phút.
- **Vé của tôi:** xem QR, gửi lại email, chuyển nhượng (QR cũ mất hiệu lực ngay, người nhận có vé mới).
- **Danh sách chờ:** hết vé thì xếp hàng; có chỗ trống hệ thống giữ vé và mời theo thứ tự.

### 🎪 Ban tổ chức

- **Sự kiện:** bản nháp, xuất bản, hủy kèm lý do; ảnh bìa; khung giờ mở bán.
- **Loại vé:** quota, giá, khung giờ vào cổng, vé nhiều lượt vào, gói nhiều vé một giá.
- **Bán hàng:** mã giảm giá, vé mời (tối đa 200 khách một lần), danh sách vé, vô hiệu vé.
- **Ngày diễn ra:** đăng ký và thu hồi thiết bị cổng, số liệu vào cổng trực tiếp, lịch sử quét.
- **Sau sự kiện:** doanh thu theo loại vé, phân tích 7/30/90 ngày, xuất CSV, trạng thái email đã gửi.

### 📷 Nhân viên cổng

- Quét bằng **camera** hoặc **máy quét** USB/Bluetooth.
- Kết quả rõ ràng: cho vào, vé đã dùng, sai sự kiện, ngoài khung giờ, vé bị vô hiệu.
- **Mất mạng vẫn làm việc**, đồng bộ lại khi có mạng.

### 🛡️ Quản trị

- Người dùng và role, khóa và mở khóa tài khoản.
- Giao dịch, hoàn tiền, hồ sơ tài chính cần xử lý.
- Cấp và thu hồi quyền soát vé offline cho thiết bị.
- Trung tâm kiểm toán: tra cứu, dòng thời gian, đối soát, xuất dữ liệu.

## 📸 Giao diện

| Khám phá sự kiện | Chi tiết và chọn vé |
|:---:|:---:|
| ![Danh sách sự kiện âm nhạc](docs/images/events.jpg) | ![Trang chi tiết sự kiện với các loại vé](docs/images/event-detail.jpg) |
| **Sự kiện của ban tổ chức** | **Báo cáo bán vé** |
| ![Danh sách sự kiện của ban tổ chức](docs/images/manage-events.jpg) | ![Báo cáo bán vé theo thời gian](docs/images/reports.jpg) |
| **Tổng quan quản trị** | **Trung tâm kiểm toán** |
| ![Tổng quan hệ thống](docs/images/admin-overview.jpg) | ![Trung tâm kiểm toán](docs/images/audit.jpg) |

<sub>Ảnh chụp từ môi trường phát triển với dữ liệu mẫu; thanh toán là giả lập.</sub>

### Bản đồ màn hình

| Vai trò | Đường dẫn chính |
|---|---|
| Khách | `/`, `/events`, `/events/:eventId`, `/policies/tickets` |
| Tài khoản | `/login`, `/register`, `/forgot-password`, `/me/profile` |
| Người mua | `/checkout/:id`, `/payment/result`, `/me/tickets`, `/me/waitlist` |
| Ban tổ chức | `/manage`, `/manage/events/:eventId/*` |
| Soát vé | `/checkin` |
| Quản trị | `/admin`, `/admin/users`, `/admin/payments`, `/admin/devices`, `/admin/offline-authority`, `/admin/audit` |

## 🔄 Luồng hoạt động

### Mua vé

```mermaid
sequenceDiagram
    actor B as Người mua
    participant T as ticketing-platform
    participant K as Kafka
    B->>T: Đặt chỗ (loại vé, số lượng, mã giảm giá)
    T-->>B: Giữ chỗ ~10 phút, vé RESERVED
    B->>T: Thanh toán (MOCK / FREE)
    T->>K: payment-completed
    K->>T: Ký QR, vé ISSUED
    T->>K: ticket-issued
    K->>T: Đưa email vé vào hàng đợi gửi
    B->>T: Xem vé và QR
```

Quá hạn giữ chỗ hoặc thanh toán thất bại thì vé bị hủy, quota và lượt mã giảm giá được trả lại.

### Trạng thái của một vé

```mermaid
stateDiagram-v2
    [*] --> RESERVED: đặt chỗ
    [*] --> ISSUED: vé mời
    RESERVED --> ISSUED: thanh toán xong
    RESERVED --> CANCELLED: hết hạn hoặc thanh toán lỗi
    ISSUED --> VOID: vô hiệu
    ISSUED --> REFUNDED: hoàn tiền
    ISSUED --> TRANSFERRED: chuyển nhượng
```

Chỉ vé `ISSUED` mới vào được cổng.

### Soát vé khi mất mạng

```mermaid
sequenceDiagram
    actor A as Quản trị
    participant D as Thiết bị cổng
    participant S as Máy chủ
    A->>S: Chỉ định và kích hoạt thiết bị cho sự kiện
    D->>S: Tải gói dữ liệu đã ký, lấy lease (khi còn mạng)
    Note over D: Mất mạng
    D->>D: Kiểm chữ ký, sự kiện, khung giờ, vé bị từ chối
    D->>D: Kết quả TẠM THỜI, lưu hàng đợi
    Note over D: Có mạng lại
    D->>S: Đồng bộ
    S-->>D: Kết quả CHÍNH THỨC
```

Kết quả chính thức có thể khác kết quả tạm: hai cổng cùng offline quét một vé thì lượt ghi trước được chấp nhận, lượt sau là `DUPLICATE`.

| Kết quả | Ý nghĩa | Nhân viên nên làm |
|---|---|---|
| `ACCEPTED` | hợp lệ | cho vào |
| `DUPLICATE` | đã dùng hết số lượt | từ chối, nghi sao chép QR |
| `INVALID_SIGNATURE` | QR không do hệ thống ký hoặc hỏng | từ chối |
| `WRONG_EVENT` | sai sự kiện | chỉ sang đúng cổng |
| `EXPIRED_WINDOW` | ngoài khung giờ vào | từ chối |
| `TICKET_VOIDED` | vé đã vô hiệu, hoàn tiền hoặc chuyển nhượng | từ chối |
| `EVENT_CANCELLED`, `EVENT_NOT_ACTIVE` | sự kiện đã hủy hoặc chưa mở cửa | từ chối |
| `DEVICE_NOT_FOUND`, `DEVICE_REVOKED` | thiết bị không hợp lệ | báo quản trị |

Quy tắc đầy đủ (giá, mã giảm giá, gói vé, danh sách chờ, chuyển nhượng, VNPay): [nghiệp vụ](docs/system/business-flows.md).

## 🏗️ Kiến trúc

```mermaid
flowchart LR
    web["Web (React PWA)"] --> nginx["NGINX :5173"]
    mobile["Mobile (Expo)"] --> identity
    mobile --> ticketing

    nginx --> identity["identity-service :8087"]
    nginx --> ticketing["ticketing-platform :8091"]
    nginx --> audit["audit-service"]

    identity -->|outbox| kafka[("Kafka<br/>SASL + ACL")]
    ticketing <-->|outbox| kafka
    kafka --> audit

    identity --> pg[("PostgreSQL 16<br/>3 database")]
    ticketing --> pg
    audit --> pg
    ticketing --> s3[("Object storage")]
```

| Thư mục | Vai trò |
|---|---|
| [`backend/identity-service`](backend/identity-service) | tài khoản, JWT, role |
| [`backend/ticketing-platform`](backend/ticketing-platform) | modular monolith: `catalog`, `payment`, `checkin`, `notification`, `reporting` |
| [`backend/audit-service`](backend/audit-service) | nhật ký kiểm toán tập trung |
| [`backend/audit-contract`](backend/audit-contract) | định dạng sự kiện kiểm toán dùng chung |
| [`frontend`](frontend) | ứng dụng web |
| [`mobile`](mobile) | ứng dụng Android/iOS |
| [`docker`](docker), [`scripts`](scripts) | khởi tạo hạ tầng; chạy local, dữ liệu mẫu, QA |
| [`docs`](docs) | tài liệu |

| Module trong `ticketing-platform` | Nội dung |
|---|---|
| `catalog` | sự kiện, loại vé, mã giảm giá, đặt chỗ, vé, chuyển nhượng, khách mời, danh sách chờ |
| `payment` | MOCK, FREE, VNPay; đối soát và hoàn tiền |
| `checkin` | thiết bị cổng, soát online, quyền và đồng bộ offline |
| `notification` | hàng đợi email bền vững, gửi SMTP |
| `reporting` | báo cáo, CSV, phân tích |

**Nguyên tắc thiết kế**

- **Outbox:** sự kiện được ghi cùng transaction nghiệp vụ rồi mới đẩy lên Kafka, nên không mất khi Kafka tạm dừng. Giao ít nhất một lần, consumer tự khử trùng.
- **Dead-letter:** mỗi topic nghiệp vụ có một `<topic>.DLT`.
- **Module tách biệt:** không gọi thẳng bảng của nhau, chỉ qua port hoặc sự kiện.

Chi tiết: [kiến trúc](docs/system/overview.md) · [database](docs/system/database.md) · [API](docs/api/README.md).

## 🔐 Bảo mật

- Access token JWT (RS256) sống 15 phút, refresh token 7 ngày.
- Ba role `USER`, `ORGANIZER`, `ADMIN`; thiết bị cổng dùng khóa riêng `X-Device-Key`, chỉ hiện một lần.
- Quyền nhạy cảm được hỏi lại `identity-service` lúc gọi, nên thu hồi role có hiệu lực ngay.
- Dữ liệu của người khác trả `404`, không dò được id.
- Mỗi service có tài khoản database và Kafka riêng với quyền tối thiểu.
- CSV xuất ra được chống chèn công thức.

Ai được làm gì: [ma trận phân quyền](docs/system/roles-permissions.md).

## 🚀 Chạy nhanh

**Cần có:** Git, Docker Desktop (Compose v2), khoảng 8 GB RAM trống. Không cần cài Java hay Node.

**1. Lấy code và tạo file cấu hình**

```bash
git clone https://github.com/SE2026-30-2/reliable-event-ticketing.git
cd reliable-event-ticketing
cp .env.example .env
```

**2. Điền `.env`**

- Thay các giá trị `change-me`.
- Sinh `NOTIFICATION_TOKEN_KEY` (**bắt buộc**, giá trị mẫu không dùng được):

```bash
openssl rand -base64 32
```

```powershell
# PowerShell, khi máy không có openssl
$b = New-Object byte[] 32; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); [Convert]::ToBase64String($b)
```

**3. Khởi động**

```bash
docker compose up -d --build
docker compose ps          # đợi các dịch vụ báo healthy
```

Lần đầu mất khá lâu vì phải tải image và thư viện.

**4. Mở ứng dụng**

| Địa chỉ | Là gì |
|---|---|
| <http://localhost:5173> | ứng dụng web |
| <http://localhost:8087/swagger-ui.html> | API tài khoản |
| <http://localhost:8091/swagger-ui.html> | API bán vé và soát vé |
| <http://localhost:8086> | Kafka UI |

**Tài khoản demo:** `admin@ticketing.local` / `Admin@12345`. Chỉ có khi `.env` bật `db/dev-seed` (mẫu đã bật); không dùng ở môi trường chung.

### Đi thử một vòng

1. Đăng nhập, vào `/manage`, tạo sự kiện, thêm loại vé rồi **xuất bản**.
2. Mở trang sự kiện, chọn vé, thanh toán giả lập.
3. Vào `/me/tickets` để xem mã QR.
4. Trong trang quản lý sự kiện, mở tab **Thiết bị**, đăng ký một thiết bị và lưu khóa.
5. Trên máy hoặc tab khác, mở `/checkin`, nhập khóa và quét QR. Quét lần hai sẽ bị từ chối.

Người mua mới cần xác minh email trước khi đặt vé. Chưa có hộp thư thử thì đặt `TICKETING_REQUIRE_VERIFIED_EMAIL=false` trong `.env` máy mình.

### Cấu hình thường dùng

| Biến trong `.env` | Tác dụng |
|---|---|
| `NOTIFICATION_TOKEN_KEY` | khóa niêm phong token trong email, bắt buộc |
| `TICKETING_REQUIRE_VERIFIED_EMAIL` | bắt xác minh email khi mua |
| `TICKETING_PAYMENT_MOCK_ENABLED` | thanh toán giả lập |
| `TICKETING_PAYMENT_VNPAY_ENABLED` | VNPay, mặc định tắt |
| `MAIL_MODE` | `CAPTURE` (mặc định, không gửi ra ngoài) hoặc `SMTP` |
| `CORS_ALLOWED_ORIGINS` | địa chỉ web được gọi API |

Danh sách đầy đủ: [.env.example](.env.example) và [cài đặt](docs/setup.md).

### Bật thêm khi cần

<details>
<summary><b>Tải ảnh bìa sự kiện</b></summary>

Tạo tài khoản lưu trữ một lần (PowerShell):

```powershell
./scripts/object-storage/provision.ps1
```

</details>

<details>
<summary><b>Soát vé offline trên web</b></summary>

Máy chủ cần một khóa ký riêng cho gói dữ liệu offline. Chạy trong Git Bash sau khi stack đã lên:

```bash
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out bundle-key.pem
docker cp bundle-key.pem ticketing-platform:/app/keys/bundle-key.pem
rm bundle-key.pem
```

Thêm vào `.env`:

```text
TICKETING_CHECKIN_OFFLINE_BUNDLE_SIGNING_KEY_PATH=/app/keys/bundle-key.pem
TICKETING_CHECKIN_OFFLINE_BUNDLE_KEY_ID=local-bundle-1
```

Rồi `docker compose up -d ticketing-platform`. Sau đó ADMIN tạo và kích hoạt quyền offline cho thiết bị ở trang *Quyền offline*.

</details>

<details>
<summary><b>Ứng dụng mobile</b></summary>

```bash
cd mobile
npm ci
npm start
```

Mở bằng Expo Go (SDK 58), điện thoại cùng Wi-Fi với máy chạy backend. Xem [mobile/README.md](mobile/README.md).

</details>

## 🔄 Cập nhật sau khi pull

```bash
git pull
docker compose up -d --build
```

So `.env` với `.env.example` để bổ sung biến mới.

> **Đã chạy bản cũ và `ticketing-platform` báo lỗi Flyway ở phiên bản 27?** Làm theo mục [Nâng cấp từ bản cũ](docs/setup.md#nâng-cấp-từ-bản-cũ-lỗi-flyway-phiên-bản-27). Đừng xóa volume.

Dừng hệ thống: `docker compose down`. Thêm `-v` sẽ **xóa toàn bộ dữ liệu và khóa ký vé**.

## 🛠️ Phát triển

Thành viên mới đọc **[hướng dẫn phát triển](docs/development.md)**: chạy, sửa code, tìm lỗi và gửi pull request.

Cần Java 21 và Node 22.

| Việc | Lệnh |
|---|---|
| Test một service backend | `cd backend && ./mvnw -B -ntp -pl ticketing-platform -am verify` |
| Chạy web ở chế độ dev | `cd frontend && npm ci && npm run dev` |
| Kiểm tra web | `npm run lint && npm run test:unit && npm run build` |
| Kiểm tra Compose | `docker compose --env-file .env.example config --quiet` |

Chạy backend từ mã nguồn (Windows): `scripts/local-hybrid/start.ps1`. Xem thêm [cách chạy test](docs/qa/testing.md).

### Cấu trúc thư mục

```text
reliable-event-ticketing/
├── backend/      identity-service, ticketing-platform, audit-service, audit-contract
├── frontend/     web React (Vite, Tailwind)
├── mobile/       ứng dụng Expo cho Android và iOS
├── docker/       khởi tạo PostgreSQL, Kafka; lớp Compose cho Dev và QA
├── scripts/      chạy local, dữ liệu mẫu, QA, máy quét giả lập
├── docs/         tài liệu và bằng chứng kiểm thử
└── docker-compose.yml
```

## 🩺 Gỡ lỗi thường gặp

| Triệu chứng | Cách xử lý |
|---|---|
| Compose báo `set ... in .env` | `.env` thiếu biến đó; so với `.env.example` |
| `identity-service` hoặc `ticketing-platform` khởi động lại liên tục, log nhắc `NOTIFICATION_TOKEN_KEY` | khóa chưa sinh hoặc không đúng 32 byte |
| Cổng bị chiếm | tắt chương trình đang dùng 5173, 8087, 8091, 5436, 9092, 8086, 9000 |
| Đặt vé trả `403` | email chưa xác minh |
| Đặt vé trả `409` | hết vé, hoặc đang có người trong danh sách chờ |
| Tải ảnh lỗi | chưa chạy `provision.ps1` |
| Soát vé offline báo chưa cấu hình | chưa tạo khóa gói offline |
| Muốn xem log | `docker compose logs -f ticketing-platform` |

Nhiều hơn: [docs/setup.md](docs/setup.md#troubleshooting).

## ⚠️ Giới hạn hiện tại

- Chỉ dùng thanh toán giả lập; VNPay tắt mặc định.
- Một broker Kafka và một PostgreSQL: đủ cho phát triển, chưa dự phòng.
- Giới hạn tần suất lưu trong bộ nhớ từng instance.
- Thiết bị offline chưa biết vé vừa bị hủy hoặc đã dùng ở cổng khác cho tới khi đồng bộ.

## 📚 Tài liệu

**Người đánh giá và thành viên mới bắt đầu ở [Bản đồ dự án](docs/PROJECT-MAP.md):** đề bài → giải pháp → mã nguồn → kiểm thử.

| | |
|---|---|
| [Mục lục](docs/README.md) | toàn bộ tài liệu |
| [Cài đặt và cấu hình](docs/setup.md) | biến môi trường, VNPay sandbox, email |
| [Kiến trúc](docs/system/overview.md) · [Database](docs/system/database.md) | hệ thống được dựng thế nào |
| [Nghiệp vụ](docs/system/business-flows.md) · [Phân quyền](docs/system/roles-permissions.md) | hệ thống làm gì, ai được làm |
| [API](docs/api/README.md) | endpoint của ba dịch vụ |
| [Triển khai](docs/operations/dev-deployment.md) | vận hành, backup, khôi phục |

## 🤝 Đóng góp

1. Tạo nhánh từ `main`: `feat/…`, `fix/…`, `docs/…`, `chore/…`.
2. Commit theo [Conventional Commits](https://www.conventionalcommits.org/).
3. Chạy kiểm tra của phần đã sửa, rồi mở pull request vào `main`.

Đọc [CONTRIBUTING.md](CONTRIBUTING.md) và [AGENTS.md](AGENTS.md) trước khi bắt đầu. Không commit `.env`, khóa hay mật khẩu thật.

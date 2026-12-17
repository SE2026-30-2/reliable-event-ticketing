# Reliable Event Ticketing - Chạy local và vận hành

> **Triển khai Development chính thức (đa dịch vụ, Kafka SASL/SCRAM, 3 database):** xem `docs/dev-deployment.md` — dùng `scripts/audit-cutover/dev-compose.sh`. Tài liệu này là hướng dẫn chạy nhanh trên máy cá nhân; đừng dùng `docker compose down -v` trên môi trường đã có dữ liệu.


## Docker PostgreSQL migration

Both databases now share one PostgreSQL container. Before starting the apps with existing volumes, follow [postgres-migration.md](postgres-migration.md).

## Yêu cầu

- **JDK 21** (cần `javac`, không chỉ JRE — build lỗi `release version 21 not supported` nghĩa là máy chỉ có JRE; đặt `JAVA_HOME` tới một JDK 21)
- Maven Wrapper (`mvnw`) có sẵn trong từng module, không cần cài Maven
- Node.js 20+ và npm (frontend)
- Docker Engine + Docker Compose v2 (`docker compose`)

## Chạy toàn bộ bằng Docker Compose

Cần file `.env` (không nằm trong git): Compose từ chối chạy nếu thiếu mật khẩu DB. Các Dockerfile build ứng dụng trong container:

```bash
cp .env.example .env     # rồi sửa mật khẩu; bản mẫu đã bật chế độ demo (xem bảng dưới)

docker compose up -d --build
docker compose ps        # đợi tất cả (healthy), app mất ~40s
```

Frontend cũng có thể chạy riêng để phát triển:

```bash
cd frontend
cp .env.example .env     # tùy chọn: mặc định đã trỏ localhost:8087 / localhost:8091
npm install
npm run dev              # http://localhost:5173
```

Dừng: `docker compose down` (thêm `-v` sẽ xóa volume DB và khóa ký). Đổi mật khẩu trong `.env` sau khi volume đã tạo không đổi mật khẩu trong PostgreSQL; cập nhật role tương ứng bằng `ALTER ROLE` trước khi áp dụng cấu hình mới.

## Bảng port

| Thành phần                      | Host port                                | Ghi chú                                                                          |
| ------------------------------- | ---------------------------------------- | -------------------------------------------------------------------------------- |
| Frontend (Vite dev)             | 5173                                     |                                                                                  |
| `ticketing-platform`            | 8091                                     | container nghe 8080 (`SERVER_PORT`), map `8091:8080`; Swagger `/swagger-ui.html` |
| `identity-service`              | 8087                                     | Swagger `/swagger-ui.html`                                                       |
| Kafka UI                        | 8086                                     | chỉ bind loopback                                                                |
| Kafka broker                    | 9092 (host) / 29092 (trong mạng compose) | loopback                                                                         |
| Zookeeper                       | 2181                                     | loopback                                                                         |
| PostgreSQL `ticketing_platform` | 5436                                     | loopback, user `ticketing_app`                                                   |
| PostgreSQL `identity_service`   | 5436                                     | loopback, user `identity_app`                                                    |

## Biến môi trường

Compose đã đặt sẵn giá trị đúng cho mạng nội bộ; dưới đây là các biến đáng chú ý của `ticketing-platform` (mặc định khi chạy ngoài Docker nằm trong `application.properties`).

| Biến                                                                               | Mặc định                                                                | Ý nghĩa                                                                                                                                                                                                                                   |
| ---------------------------------------------------------------------------------- | ----------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `SPRING_DATASOURCE_URL/USERNAME`                                                   | `jdbc:postgresql://localhost:5436/ticketing_platform` / `ticketing_app` | DB                                                                                                                                                                                                                                        |
| `SPRING_DATASOURCE_PASSWORD`                                                       | **bắt buộc, không có mặc định**                                         | app không khởi động nếu thiếu; compose lấy từ `TICKETING_DB_PASSWORD` / `IDENTITY_DB_PASSWORD` trong `.env`                                                                                                                               |
| `SPRING_KAFKA_BOOTSTRAP_SERVERS`                                                   | `localhost:9092`                                                        | trong compose: `broker:29092`                                                                                                                                                                                                             |
| `SECURITY_JWT_JWK_SET_URI`                                                         | `http://localhost:8087/.well-known/jwks.json`                           | nơi lấy public key của identity-service                                                                                                                                                                                                   |
| `TICKETING_QR_PRIVATE_KEY_PATH`                                                    | `./keys/ticket_signing_key.pem`                                         | khóa ký QR; compose mount volume `ticketing-platform-keys`                                                                                                                                                                                |
| `TICKETING_QR_REQUIRE_EXISTING_KEY`                                                | `false`                                                                 | `true` = không tự sinh khóa mới khi thiếu file (bật sau lần khởi động đầu, vì đổi khóa vô hiệu mọi QR đã phát)                                                                                                                            |
| `TICKETING_RESERVATION_EXPIRY_MINUTES`                                             | `10`                                                                    | thời gian giữ chỗ chưa thanh toán                                                                                                                                                                                                         |
| `TICKETING_PAYMENT_SUCCESS_RATE`                                                   | `0.9`                                                                   | tỉ lệ thành công của mock gateway khi không `forceOutcome`                                                                                                                                                                                |
| `TICKETING_REQUIRE_VERIFIED_EMAIL`                                                 | `true`                                                                  | đặt chỗ/danh sách chờ cần email đã xác minh. Có thể tắt khi demo cục bộ. Cấu hình production luôn bật.                                                                                                                                    |
| `TICKETING_TRANSFER_MAX` / `TICKETING_TRANSFER_CUTOFF_MINUTES`                     | `2` / `60`                                                              | số lần một vé được chuyển nhượng (0 = tắt) / đóng chuyển nhượng trước giờ bắt đầu                                                                                                                                                         |
| `TICKETING_WAITLIST_INTERVAL_MS`                                                   | `30000`                                                                 | chu kỳ job cấp quota cho danh sách chờ                                                                                                                                                                                                    |
| `TICKETING_PAYMENT_PROVIDER` (đã bỏ khỏi `.env`) | `mock` | Không cần đặt nữa; chỉ còn là giá trị dự phòng tương thích nếu ai đó vẫn đặt. Thứ tự ưu tiên: biến `TICKETING_PAYMENT_*` tường minh > biến này > mặc định (MOCK bật, VNPay tắt) |
| `ticketing.payment.mock.enabled`, `ticketing.payment.mock.customer-checkout-enabled`, `ticketing.payment.mock.authorized-accounts` | theo provider cũ; danh sách rỗng | MOCK dùng cho dev/QA/seed. Checkout thường chỉ thấy MOCK khi `customer-checkout-enabled=true` hoặc email nằm trong `authorized-accounts` (phân tách bằng dấu phẩy). Backend từ chối MOCK trực tiếp (403) dù frontend ẩn |
| `ticketing.payment.vnpay.enabled`, `...vnpay.initiation-enabled`, `...vnpay.recovery-enabled`, `...vnpay.environment` | theo provider cũ; `false`; `false`; `VNPAY_SANDBOX` | Bật bean VNPay, cho phép tạo thanh toán VNPay, bật job đối soát; `VNPAY_PRODUCTION` bắt buộc tắt MOCK và `allow-force-outcome`, nếu không app không khởi động |
| `ticketing.payment.vnpay.refund-enabled` (env `TICKETING_PAYMENT_VNPAY_REFUND_ENABLED`) | `false` | Khoá gửi lệnh hoàn tiền sang VNPay: khi `false`, refund thủ công trả `409` và job đối soát không gửi lệnh refund mới (chỉ tra cứu lệnh đã gửi). Giữ `false` ở giai đoạn G5-A |
| `VNPAY_TMN_CODE`, `VNPAY_HASH_SECRET`                                              | rỗng                                                                    | mã website và khóa bí mật của tài khoản merchant VNPay (không commit)                                                                                                                                                                     |
| `VNPAY_RETURN_URL`                                                                 | rỗng                                                                    | trang frontend người mua được đưa về, vd `http://localhost:5173/payment/result`                                                                                                                                                           |
| `VNPAY_PAY_URL`, `VNPAY_API_URL`                                                   | URL sandbox                                                             | đổi sang URL production khi chạy thật                                                                                                                                                                                                     |
| `TICKETING_PAYMENT_RECONCILE_MS`                                                   | `60000`                                                                 | chu kỳ job đối soát thanh toán VNPay                                                                                                                                                                                                      |
| `TICKETING_PAYMENT_ALLOW_FORCE_OUTCOME`                                            | `false`                                                                 | cho phép client ép kết quả thanh toán (chỉ để demo; `.env.example` bật `true`). Khi `false`, gửi `forceOutcome` bị `400`                                                                                                                  |
| `TICKETING_RESERVATION_MAX_ACTIVE_PER_EMAIL`                                       | `10`                                                                    | số vé tối đa một **tài khoản** được giữ `RESERVED` cùng lúc (vượt → `429`)                                                                                                                                                                |
| `TICKETING_RATE_LIMIT_RESERVATIONS` / `_PAYMENTS` / `_RESENDS` / `_WINDOW_SECONDS` | `10` / `20` / `5` / `60`                                                | giới hạn theo IP cho `POST …/reservations`, `POST /api/payment/requests`, `POST /api/ticket/{id}/resend`. Chuyển nhượng (5) và danh sách chờ (10) chỉnh bằng property `ticketing.rate-limit.transfers-per-window` / `waitlist-per-window` |
| `TICKETING_RATE_LIMIT_TRUST_FORWARDED_FOR`                                         | `false`                                                                 | `true` **chỉ** khi sau reverse proxy luôn ghi đè `X-Forwarded-For`; ngược lại client tự bịa IP để né giới hạn                                                                                                                             |
| `TICKETING_OUTBOX_RETENTION_DAYS`                                                  | `7`                                                                     | giữ dòng outbox đã relay bao lâu trước khi xóa                                                                                                                                                                                            |
| `MANAGEMENT_ENDPOINTS_EXPOSURE`                                                    | `health,info`                                                           | endpoint Actuator được mở (cả hai app); thêm `prometheus` chỉ khi cổng được bảo vệ ở tầng mạng                                                                                                                                            |
| `SPRING_FLYWAY_LOCATIONS` (identity-service)                                       | `classpath:db/migration`                                                | `.env.example` thêm `classpath:db/dev-seed` để seed ADMIN demo — **không dùng ở nơi thật**                                                                                                                                                |
| `CORS_ALLOWED_ORIGINS`                                                             | `http://localhost:5173`                                                 | cả hai app                                                                                                                                                                                                                                |
| `FRONTEND_BASE_URL`                                                                | `http://localhost:5173`                                                 | dùng dựng link trong email xác thực/đặt lại mật khẩu                                                                                                                                                                                      |
| `MAIL_HOST/PORT/USERNAME/PASSWORD`                                                 | Mailtrap sandbox, rỗng                                                  | thông tin SMTP dùng để gửi thư xác minh, đặt lại mật khẩu và thông báo vé                                                                                                                                                                  |
| `MAIL_FROM`                                                                        | `no-reply@ticketing.example`                                            | địa chỉ mẫu — thay bằng sender/domain đã xác minh với nhà cung cấp SMTP trước khi gửi mail                                                                                                                                             |
| `MAIL_SMTP_AUTH` / `MAIL_STARTTLS`                                                 | `true` / `true`                                                         | cổng 587 của hầu hết nhà cung cấp cần cả hai                                                                                                                                                                                              |

Frontend (`frontend/.env`): `VITE_USER_SERVICE_URL` (mặc định `http://localhost:8087`), `VITE_TICKETING_SERVICE_URL` (mặc định `http://localhost:8091`).

## Cấu hình backend khi phát hành

Áp dụng `docker-compose.production.yml` sau `docker-compose.yml` để tắt MOCK và `forceOutcome`, bỏ demo seed, yêu cầu email đã xác minh và nạp khóa ký QR đã cấp. Dùng file môi trường của deployment và hạ tầng staging/production. Kiểm tra cấu hình trước khi khởi động.

```bash
docker compose --env-file /path/to/deployment.env -f docker-compose.yml -f docker-compose.production.yml config --quiet
```

- Khôi phục khóa ký QR từ kho bí mật hoặc bản sao lưu trước khi chạy backend. Diễn tập nâng cấp Flyway và khôi phục cả hai database trên staging. Kiểm tra phát hành, quét vé và gửi email trên bản build sẽ phát hành.
- Dùng `/actuator/health/liveness` để kiểm tra tiến trình và `/actuator/health/readiness` để nhận lưu lượng. Cấu hình production đưa PostgreSQL vào readiness của mỗi backend. Đặt cổng quản trị và hạ tầng Kafka, PostgreSQL, object storage trong mạng riêng. Theo dõi tuổi payment `PENDING`, Kafka lag và số bản ghi `.DLT`.
- Cấp các topic Kafka và topic `.DLT` trước khi chạy consumer nếu broker tắt tự tạo topic. Topic `.DLT` cần hỗ trợ cùng các partition với topic gốc. Chỉ thêm `prometheus` vào `MANAGEMENT_ENDPOINTS_EXPOSURE` khi đã bảo vệ cổng quản trị ở tầng mạng.
- Bật VNPay qua `TICKETING_PAYMENT_VNPAY_ENABLED=true` sau khi merchant được phê duyệt. Cấp merchant code, secret và ba URL HTTPS production (`VNPAY_PAY_URL`, `VNPAY_API_URL`, `VNPAY_RETURN_URL`). Bật khởi tạo và đối soát sau khi kiểm tra IPN và `querydr` qua merchant. Giữ `TICKETING_PAYMENT_VNPAY_REFUND_ENABLED=false` đến khi nghiệm thu hoàn tiền, gồm quy tắc vé có thể đã check-in offline.

## Thanh toán VNPay sandbox

1. Đăng ký merchant sandbox tại `sandbox.vnpayment.vn/devreg` — VNPay gửi email chứa `TmnCode` và `HashSecret` (đây là thông tin của riêng bạn; hệ thống **không** kèm sẵn).
2. `.env`: `TICKETING_PAYMENT_VNPAY_ENABLED=true`, `TICKETING_PAYMENT_VNPAY_INITIATION_ENABLED=true`, `VNPAY_TMN_CODE`, `VNPAY_HASH_SECRET`, `VNPAY_RETURN_URL=http://localhost:5173/payment/result`. Khởi động lại `ticketing-platform`.
2b. **Truststore JVM (nếu `querydr` báo `PKIX path building failed`)**: JDK cũ thiếu root Sectigo R46 mà `sandbox.vnpayment.vn` (ZeroSSL) dùng. Chạy `scripts/create-ticketing-truststore.ps1` (có kiểm tra fingerprint; tái lập được, không commit file kết quả) để tạo `output/local-runtime/ticketing-truststore.jks` = bản sao `cacerts` của JDK + root công khai `Sectigo Public Server Authentication Root R46` (SHA-256 `7BB647A6…F25A06`, xuất từ kho chứng chỉ Windows, kiểm tra fingerprint). `scripts/start-local.ps1` tự thêm `-Djavax.net.ssl.trustStore` khi file tồn tại (file nằm trong thư mục git-ignored, chỉ chứa chứng chỉ công khai). Không bao giờ tắt kiểm tra TLS; cách khác là nâng JDK.
3. **IPN cần URL công khai**: VNPay không gọi được `localhost`. Chạy `ngrok http 8091` rồi đăng ký `https://<id>.ngrok-free.app/api/payment/vnpay/ipn` trong cổng merchant (mục cấu hình IPN). Không có IPN vẫn chạy được: khi người mua quay về `/payment/result` và job đối soát (60s) sẽ hỏi lại VNPay bằng `querydr`.
4. Thẻ test của sandbox: ngân hàng **NCB**, số thẻ `9704198526191432198`, tên `NGUYEN VAN A`, ngày phát hành `07/15`, OTP `123456` (theo tài liệu VNPay; có thể thay đổi, xem trang demo của họ).
5. Giá vé nhập theo **1/100 đồng** (vé 50.000 ₫ → `priceCents: 5000000`); sandbox giới hạn mỗi giao dịch tối thiểu 5.000 ₫ và dưới 1 tỉ ₫.

Mã hóa chữ ký (HMAC-SHA512) được kiểm thử bằng giá trị tính độc lập bằng Python; tương thích với sandbox thật chỉ xác nhận được khi bạn có credential của mình — hãy chạy thử một giao dịch trước khi tin dùng.

## Chạy app ngoài Docker (hot reload)

Giữ hạ tầng trong compose, chạy app bằng Maven. Mật khẩu DB không còn mặc định trong code nên phải nạp từ `.env`:

```bash
docker compose up -d postgres zookeeper broker
set -a; source .env; set +a
(cd backend/identity-service && SPRING_DATASOURCE_PASSWORD=$IDENTITY_DB_PASSWORD SPRING_FLYWAY_LOCATIONS=$IDENTITY_SERVICE_FLYWAY_LOCATIONS ./mvnw spring-boot:run)   # :8087
(cd backend/ticketing-platform && SPRING_DATASOURCE_PASSWORD=$TICKETING_DB_PASSWORD TICKETING_PAYMENT_ALLOW_FORCE_OUTCOME=$TICKETING_PAYMENT_ALLOW_FORCE_OUTCOME ./mvnw spring-boot:run)   # :8091
```

Lần đầu `ticketing-platform` tự sinh khóa ký tại `./keys/ticket_signing_key.pem` (thư mục này bị `.gitignore`).

## Tài khoản mặc định

Chỉ khi `.env` có `IDENTITY_SERVICE_FLYWAY_LOCATIONS=classpath:db/migration,classpath:db/dev-seed` (bản `.env.example` đã bật), `identity-service` seed một ADMIN: **`admin@ticketing.local` / `Admin@12345`** — chỉ dùng local/dev/CI. Seed nằm ở `db/dev-seed/`, **không** thuộc migration mặc định nên một môi trường thật sẽ không có tài khoản mật khẩu công khai nào.

### Cấp quyền nhà tổ chức (ORGANIZER)

ADMIN vào trang **Users** của frontend bấm _Make organizer_, hoặc gọi API (người đó đăng nhập lại để token mang role mới):

```bash
curl -X PATCH localhost:8087/api/user/admin/users/<userId>/roles -H "$A" -H 'Content-Type: application/json' \
  -d '{"roles":["USER","ORGANIZER"]}'
```

Tài khoản ORGANIZER chỉ thấy và quản lý sự kiện **do chính mình tạo** (trang **Manage events**).

### Tạo ADMIN đầu tiên (môi trường thật)

1. Đăng ký tài khoản bình thường qua `POST /api/user/register` (role mặc định `USER`).
2. Nâng quyền trực tiếp trong DB một lần:
   ```sql
   -- trong database identity_service
   INSERT INTO user_roles (user_id, role)
   SELECT id, 'ADMIN' FROM users WHERE email = 'ban@congty.vn';
   ```
3. Đăng nhập lại để JWT mới mang role `ADMIN`. Các ADMIN sau đó cấp bằng `PATCH /api/user/admin/users/{id}/roles`.

## Cấu hình email (SMTP)

Email dùng cho: xác minh tài khoản và đặt lại mật khẩu (identity-service), vé kèm QR, thông báo vé bị hủy/hoàn/chuyển nhượng, và lời mời từ danh sách chờ (ticketing-platform). Điền vào `.env` rồi chạy `docker compose up -d identity-service ticketing-platform`:

```text
MAIL_HOST=smtp.example.com
MAIL_PORT=587
MAIL_USERNAME=...
MAIL_PASSWORD=...
MAIL_FROM=no-reply@ten-mien-cua-ban.vn   # phải là sender/domain đã xác minh với nhà cung cấp
```

- Để thử: Mailtrap sandbox (thư không tới hộp thư thật, xem trong web của họ). Để gửi thật: Gmail (dùng App Password, cần bật xác thực hai bước), SendGrid, Brevo, SES…
- Kafka thử lại khi gửi thất bại đối với thư xác minh, đặt lại mật khẩu và vé có QR. Ticketing ghi dấu `eventId` sau khi SMTP chấp nhận thư để bỏ qua bản tin giao lại. Nếu SMTP đã nhận thư và tiến trình dừng trước khi database commit, thư có thể được gửi lại. Thông báo hủy/chuyển nhượng và lời mời danh sách chờ hiện ghi log khi gửi lỗi.
- Link trong email dùng `FRONTEND_BASE_URL` — đổi sang domain thật khi triển khai.
- Khi SMTP đã chạy, đặt `TICKETING_REQUIRE_VERIFIED_EMAIL=true` để bắt buộc xác minh email trước khi mua.

## Kiểm tra nhanh luồng đầy đủ bằng curl

Kịch bản dưới đây dùng người mua mới đăng ký, nên cần `TICKETING_REQUIRE_VERIFIED_EMAIL=false` (mặc định của `.env.example`); nếu để `true` thì đặt chỗ trả `403` cho tới khi email được xác minh.

```bash
TOKEN=$(curl -s -X POST localhost:8087/api/user/login -H 'Content-Type: application/json' \
  -d '{"email":"admin@ticketing.local","password":"Admin@12345"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["accessToken"])')
A="Authorization: Bearer $TOKEN"; J='Content-Type: application/json'

EVENT=$(curl -s -X POST localhost:8091/api/event -H "$A" -H "$J" \
  -d '{"name":"Rock Night","venue":"Hanoi Arena","startsAt":"2030-12-01T18:00:00Z","endsAt":"2030-12-01T23:00:00Z"}' \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["eventId"])')

TT=$(curl -s -X POST localhost:8091/api/event/$EVENT/ticket-types -H "$A" -H "$J" \
  -d "{\"name\":\"GA\",\"priceCents\":100000,\"quota\":5,\"validFrom\":\"$(date -u +%FT%TZ)\",\"validUntil\":\"2030-12-02T00:00:00Z\"}" \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["ticketTypeId"])')

# người mua: đăng ký/đăng nhập một tài khoản thường
curl -s -X POST localhost:8087/api/user/register -H "$J" -d '{"email":"alice@example.com","password":"Passw0rd!!","fullName":"Alice"}' >/dev/null
BUYER=$(curl -s -X POST localhost:8087/api/user/login -H "$J" -d '{"email":"alice@example.com","password":"Passw0rd!!"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["accessToken"])')
B="Authorization: Bearer $BUYER"

RES=$(curl -s -X POST localhost:8091/api/ticket-types/$TT/reservations -H "$B" -H "$J" \
  -d '{"quantity":1,"holderName":"Alice","holderEmail":"alice@example.com"}')
RID=$(echo "$RES" | python3 -c 'import sys,json;print(json.load(sys.stdin)["reservationId"])')
TID=$(echo "$RES" | python3 -c 'import sys,json;print(json.load(sys.stdin)["tickets"][0]["ticketId"])')

curl -s -X POST localhost:8091/api/payment/requests -H "$B" -H "$J" \
  -d "{\"reservationId\":\"$RID\",\"forceOutcome\":\"COMPLETED\"}"   # forceOutcome cần TICKETING_PAYMENT_ALLOW_FORCE_OUTCOME=true (đã bật trong .env.example)
sleep 2
QR=$(curl -s localhost:8091/api/ticket/$TID -H "$B" | python3 -c 'import sys,json;print(json.load(sys.stdin)["qrPayload"])')   # status ISSUED

KEY=$(curl -s -X POST localhost:8091/api/checkin/devices -H "$A" -H "$J" -d '{"label":"Gate A"}' \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["apiKey"])')
for i in 1 2; do   # lần 1 ACCEPTED, lần 2 DUPLICATE
  curl -s -X POST localhost:8091/api/checkin -H "$J" -H "X-Device-Key: $KEY" \
    -d "{\"qrPayload\":\"$QR\",\"idempotencyKey\":\"$(python3 -c 'import uuid;print(uuid.uuid4())')\",\"clientCheckinAt\":\"$(date -u +%FT%TZ)\"}"; echo
done
curl -s localhost:8091/api/checkin/events/$EVENT/stats -H "$A"
```

## Vận hành

### Tác vụ nền

| Tác vụ                     | Chu kỳ                                                      | Việc làm                                                                                        |
| -------------------------- | ----------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| `OutboxRelayPublisher`     | 2 giây                                                      | gửi `outbox_events` chưa relay lên Kafka                                                        |
| `ExpireReservationsJob`    | 60 giây                                                     | hủy reservation quá hạn **không có thanh toán đang chờ**, trả quota và lượt coupon              |
| `WaitlistPromotionJob`     | 30 giây (`TICKETING_WAITLIST_INTERVAL_MS`)                  | cấp quota trống cho danh sách chờ, đóng các lời mời đã trả/hết hạn                              |
| `PaymentReconciliationJob` | 60 giây (`TICKETING_PAYMENT_RECONCILE_MS`), chỉ khi `vnpay` | hỏi VNPay cho payment `PENDING` quá 90 giây hoặc quá hạn; hoàn tiền các khoản `REFUND_REQUIRED` |
| `OutboxCleanupJob`         | 1 giờ                                                       | xóa dòng outbox đã relay quá `TICKETING_OUTBOX_RETENTION_DAYS` ngày                             |

### Khóa ký QR (quan trọng nhất)

- Mất hoặc sinh lại khóa ⇒ **mọi QR đã phát thành `INVALID_SIGNATURE`**, không có cách phát lại ngầm. Khóa nằm ở volume `ticketing-platform-keys` (`/app/keys/ticket_signing_key.pem`).
- Sau lần khởi động đầu (đã có file khóa), đặt `TICKETING_QR_REQUIRE_EXISTING_KEY=true` để app **từ chối khởi động** thay vì âm thầm sinh khóa mới khi mất file.
- Backup khóa (có thể dùng container tạm): `docker run --rm -v cms_ticketing-platform-keys:/k -v "$PWD":/b alpine cp /k/ticket_signing_key.pem /b/`. Giữ bản backup như một secret; `**/keys/` đã được `.gitignore`.
- Chưa có rotation (một `kid` cố định). Tương tự với khóa JWT của `identity-service` (volume `identity-service-keys`), nhưng JWT chỉ sống 15 phút nên hậu quả nhẹ hơn nhiều.

### Kafka: retry, DLT và quan sát

- Consumer lỗi sẽ retry lùi dần (1s→10s, tối đa ~30s) rồi đẩy message sang `<topic>.DLT` (ví dụ `payment-completed.DLT`). Xem bằng Kafka UI (http://localhost:8086).
- Sau khi xử lý sự cố, xác nhận tác động theo từng loại sự kiện rồi mới phát lại bản tin từ DLT với key gốc. Giới hạn quyền truy cập và thời gian lưu của các topic email, kể cả DLT, vì chúng chứa token. Với link tài khoản đã hết hạn, yêu cầu phát sinh một link mới.
- Nếu vé còn `RESERVED` với payment `COMPLETED`, kiểm tra `payment-completed.DLT` và log catalog. Job đối soát trạng thái vé chạy mỗi phút và thử phát hành lại các đơn đã thanh toán ít nhất một phút. Job cũng thu hồi những vé còn hiệu lực của các đơn hoàn tiền trước khi triển khai bản vá.
- Khi VNPay chưa xác nhận hoàn tiền, tra cứu `payment_requests.refund_request_id`, `refund_requested_at` và mã giao dịch `txn_ref` để đối chiếu trong cổng merchant. Nếu `querydr` chỉ trả về giao dịch thu tiền, yêu cầu vẫn chờ xác nhận hoàn tiền. Đối chiếu trạng thái trên cổng merchant với VNPay trước khi gửi thêm yêu cầu.

### Triển khai bản vá đối soát VNPay

- Kiểm thử merchant test trước khi mở hoàn tiền. Xác nhận một lần hoàn toàn phần trả dữ liệu có chữ ký đúng, sau đó kiểm tra `querydr` trả được trạng thái hoàn tiền cho cùng merchant, giao dịch và số tiền khi phản hồi ban đầu bị mất. Nếu merchant chỉ có thông tin hoàn tiền trên portal, cần quy trình đối soát vận hành trước khi mở luồng này.
- Đối chiếu các yêu cầu hoàn tiền đã gửi trước V13 nhưng chưa biết kết quả. Trong lúc chạy migration và đổi phiên bản, ngừng xử lý hoàn tiền trên replica cũ. Bật lại luồng khi tất cả replica chạy phiên bản mới. Giữ lại các mã yêu cầu hoàn tiền đã lưu khi xử lý rollback.
- Theo dõi số lượng và tuổi của bản ghi chờ hoàn tiền (`refund_request_id` có giá trị, `refund_rejected = false`, trạng thái `COMPLETED` hoặc `REFUND_REQUIRED`), các giao dịch `REFUND_REQUIRED` chưa có mã yêu cầu, và số vé `RESERVED` đã thanh toán. Cảnh báo khi hàng chờ tăng liên tục hoặc vượt thời gian xử lý đã cam kết.
- Đối soát VNPay và khôi phục vé dùng luồng thực thi riêng. Mỗi lượt VNPay xét tối đa 20 payment đang chờ, 20 payment đóng vì hết hạn, 12 yêu cầu hoàn tiền cần tra cứu và 2 khoản cần gửi yêu cầu hoàn tiền. Mỗi lượt catalog xét tối đa 32 đơn cho mỗi nhóm phát hành và thu hồi. Trước khi mở lưu lượng thật, đo thời gian giải quyết hàng chờ ở tải dự kiến, kể cả khi VNPay hoặc Kafka phản hồi chậm.
- Outbox: dòng `outbox_events` có `published_at IS NULL` là chưa relay (relay chạy mỗi 2 giây). Số dòng tồn đọng lớn nghĩa là Kafka không nhận được:
  `SELECT count(*) FROM outbox_events WHERE published_at IS NULL;`

### Audit và dữ liệu

- `checkin_records` là audit log append-only: không có đường UPDATE/DELETE trong ứng dụng, không nên xóa tay. Ví dụ truy vết một vé:
  `SELECT outcome, device_id, client_checkin_at, server_received_at, detail FROM checkin_records WHERE ticket_id = '<uuid>' ORDER BY id;`
- Thiết bị nghi ngờ bị lộ key: thu hồi ngay (`PATCH /api/checkin/devices/{id}/revoke`), xem các lần dùng sau đó qua `outcome = 'DEVICE_REVOKED'`, rồi đăng ký thiết bị/key mới.
- Health: `GET /actuator/health` (liveness/readiness, không kèm chi tiết) trên cả hai app. Mặc định chỉ mở `health,info`; `env`, `beans`, `heapdump`... không được mở.
- Truy vết: mọi response có header `X-Correlation-Id` và mọi dòng log có `[id]` — lấy id từ phản hồi lỗi/ảnh chụp của người dùng rồi `docker compose logs ticketing-platform | grep <id>`. Client có thể tự gửi `X-Correlation-Id` (≤64 ký tự `A-Za-z0-9._-`) để nối trace qua nhiều hop.
- Giới hạn tốc độ nằm trong bộ nhớ từng instance; nếu chạy nhiều instance hãy giới hạn ở reverse proxy hoặc dùng kho chung (Redis).
- Bảng `outbox_events`: dòng đã relay được xóa sau `TICKETING_OUTBOX_RETENTION_DAYS` ngày (job mỗi giờ); dòng chưa relay không bao giờ bị xóa.

## Kiểm thử

```bash
cd backend/ticketing-platform
./mvnw -B -ntp verify                          # unit + context smoke (không cần Docker)
./mvnw -B -ntp verify -Pintegration-tests      # thêm PostgreSQL, Kafka và RustFS qua Testcontainers
cd ../identity-service && ./mvnw test
cd ../../frontend && npm ci
npm run lint
npm run test:unit                               # Node.js test runner
npm run build                                   # Vite production build
```

GitHub Actions chạy profile `integration-tests` cho Ticketing và `verify` cho Identity. CI cũng kiểm tra cấu hình Compose demo và production, rồi dựng stack demo để kiểm tra health/API cơ bản.

## Troubleshooting

| Triệu chứng                                                                  | Nguyên nhân / cách xử lý                                                                                                                               |
| ---------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------- |
| `release version 21 not supported` khi build                                 | chỉ có JRE; cài/đặt `JAVA_HOME` tới JDK 21                                                                                                             |
| `docker compose up --build` báo không thấy jar                               | chưa chạy `./mvnw package` cho app đó                                                                                                                  |
| `ticketing-platform` mãi không healthy                                       | cần `identity-service`, Postgres và broker healthy trước; xem `docker compose logs ticketing-platform`                                                 |
| Vé kẹt ở `RESERVED` sau khi thanh toán                                       | listener Kafka chưa nhận: kiểm tra broker, topic `payment-completed` trong Kafka UI (:8086) và DLT `*.DLT`                                             |
| `docker compose up` báo thiếu `TICKETING_DB_PASSWORD`/`IDENTITY_DB_PASSWORD` | chưa có `.env`: `cp .env.example .env`                                                                                                                 |
| identity-service: `Found more than one migration with version 2`             | file migration cũ còn trong `target/`; build với `./mvnw clean package`                                                                                |
| `POST /reservations` hoặc `/payment/requests` trả 401                        | thiếu/hết hạn JWT (15 phút): đăng nhập lại — mua vé giờ cần tài khoản                                                                                  |
| `GET /api/ticket/{id}` trả 404 dù vé có thật                                 | vé thuộc tài khoản khác (cố ý trả 404 thay vì 403); ADMIN đọc được mọi vé                                                                              |
| `POST /reservations` hoặc `/payment/requests` trả 429                        | vượt giới hạn IP (xem `Retry-After`) hoặc email đang giữ quá nhiều vé `RESERVED`                                                                       |
| `forceOutcome is a demo/test hook…` (400)                                    | `TICKETING_PAYMENT_ALLOW_FORCE_OUTCOME=false` (đúng cho môi trường thật)                                                                               |
| Tạo event trả 401                                                            | JWT hết hạn (15 phút) hoặc thiếu role `ADMIN`                                                                                                          |
| Tất cả QR cũ báo `INVALID_SIGNATURE` sau khi chạy lại                        | khóa ký bị sinh lại (mất volume/file khóa); bật `TICKETING_QR_REQUIRE_EXISTING_KEY=true` sau lần đầu                                                   |
| Trình duyệt chặn gọi API (CORS)                                              | origin frontend khác `http://localhost:5173` → đặt `CORS_ALLOWED_ORIGINS` cho cả hai app                                                               |
| Quét camera không có nút                                                     | trình duyệt không hỗ trợ `BarcodeDetector`; dùng ô dán payload hoặc máy quét phần cứng                                                                 |
| Đặt chỗ trả `403` "Please verify your email…"                                | email chưa xác minh; xác minh qua link trong email rồi **làm mới phiên** (frontend tự làm), hoặc `TICKETING_REQUIRE_VERIFIED_EMAIL=false` khi demo     |
| Organizer thấy "not allowed" ở trang Manage                                  | role mới chỉ có trong token mới: đăng xuất/đăng nhập lại; hoặc chưa được ADMIN cấp `ORGANIZER`                                                         |
| Organizer nhận `404` với sự kiện có thật                                     | sự kiện thuộc tài khoản khác (cố ý trả 404 thay vì 403)                                                                                                |
| Đặt chỗ trả `409` dù còn vé                                                  | đang có người trong danh sách chờ vừa với số vé trống — quota thuộc về hàng đợi; hoặc sự kiện chưa `PUBLISHED`/đã kết thúc                             |
| Chuyển nhượng trả `409`                                                      | vé không `ISSUED`, đã đạt `TICKETING_TRANSFER_MAX`, quá sát giờ bắt đầu, hoặc đã quét vào                                                              |
| Thanh toán VNPay mãi `PENDING`                                               | IPN không tới được (localhost) — trang `/payment/result` và job đối soát sẽ hỏi lại VNPay; kiểm tra `VNPAY_*`, `docker compose logs ticketing-platform | grep -i vnpay` |
| Không nhận email                                                             | chưa cấu hình `MAIL_*` / `MAIL_FROM` chưa được nhà cung cấp xác minh; xem log                                                                          |

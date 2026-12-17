# Chạy kiểm thử

## Backend

Luôn chạy từ reactor `backend/` để `audit-contract` được build từ checkout hiện tại. Integration test cần Docker.

```powershell
cd backend
.\mvnw.cmd -B -ntp -pl ticketing-platform -am verify     # identity-service, audit-service tương tự
```

Chỉ một lớp test:

```powershell
.\mvnw.cmd -B -ntp -pl ticketing-platform -am verify "-Dit.test=Batch08OfflineSyncIT" "-Dtest=NoSuchTest" "-Dsurefire.failIfNoSpecifiedTests=false" "-Dfailsafe.failIfNoSpecifiedTests=false"
```

## Frontend

```powershell
cd frontend
npm ci
npm run lint
npm run test:unit
npm run build
```

Test trình duyệt (Playwright) dùng API giả lập. Cấu hình riêng theo từng đợt đã được gỡ khỏi repo; chỉ còn `playwright.config.mjs`.

## Mobile

Xem `mobile/README.md`, mục "Kiểm tra".

## Docker Compose

```powershell
docker compose --env-file .env.example config --quiet
```

## CI

GitHub Actions chạy test ba service backend, lint/unit/build frontend, rồi build và khởi động toàn bộ stack để kiểm tra health. Mobile có workflow riêng.

## Chưa được kiểm thử tự động

Camera và thiết bị thật, mất mạng thật, VNPay sandbox bằng tài khoản merchant, gửi email thật, tải lớn.

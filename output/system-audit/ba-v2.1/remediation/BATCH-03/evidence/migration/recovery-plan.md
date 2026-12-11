# Recovery plan - V14 + V15 on the main ticketing_platform database

Applies only to the local development stack. Never run `docker compose down -v`, never drop the volume.

1. Stop the Ticketing application (`java com.ticketing.TicketingPlatformApplication`, port 8091) by its verified PID.
2. Restore from the pre-migration backup (kept outside the repository; name and SHA-256 in `migration-verification.json`):
   - create a scratch database, `pg_restore --no-owner --no-privileges` into it, compare counts (3 events, 6 ticket types, 29 tickets, 10 payments, Flyway V13);
   - only after the comparison is good, and only if the main database is unusable, restore into the main database in a maintenance window.
3. Application rollback does NOT require a database rollback: V14/V15 are additive. The previous build ignores the new columns, except that the old image upload path would need the `content` column NOT NULL again (do not run the old build against a V15 database that already holds object-storage images).
4. Object storage: bucket data lives in the Docker named volume `object-storage-data`; image metadata lives in PostgreSQL. A restored database without the matching volume leaves READY rows without objects (the API then answers 404 for those images, never serves wrong bytes).
5. Verify: Flyway history, `/actuator/health`, counts, one image GET.

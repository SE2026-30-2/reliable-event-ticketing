# Seed idempotency and historical preservation (executed 2026-12-11)

## Strict idempotency (3rd apply, after no-op detection was added to the seed script)
Row-content hashes (md5 over full row text ordered by id) taken before and after the apply were identical for
events, ticket_types, tickets, payment_requests, outbox_events and event_images. Apply output:
created=0 enriched=0 typesAdded=0 unchanged=60. The events table has no updated_at column, no audit table
exists, and event updates emit no outbox event, so there was no side-effect channel; the earlier 2nd apply
re-PATCHed the 3 preserved events with identical values (harmless), which the script now skips.

```
events|60|2de01a4e4de87f247bd3a777db93533e
ticket_types|180|d1f20d99875c448693cb6e094dc6be4c
tickets|29|c62e737260df9fe291508f776ff19ad8
payment_requests|10|fc2e8fe1c8b672fce8309bf79cb28ed0
outbox|66|5c2056ccc1435ae9f8cab31e943f3296
images|60|b1d61a16756c4401cbbd17dc475c6b5d
```

## Preservation by value (isolated restore of the pre-seed backup, dropped afterwards; main DB untouched)
Backup: _db-backups/.../ticketing_platform_pre-seed_*.dump (outside the repository).
- tickets: 29 rows, md5 c62e7372... identical in backup and live DB.
- payment_requests: 10 rows, md5 fc2e8fe1... identical.
- the 6 original ticket_types rows: md5 3e7727bc... identical (seed only added rows).
- the 3 original event_id values unchanged (c543a2f4..., 46d897b4..., 63633edd...).
Backup restorability: pg_restore into a temporary database succeeded; temporary database dropped; remaining
databases: postgres, ticketing_platform, wp01_ticketing_20261210 (pre-existing).

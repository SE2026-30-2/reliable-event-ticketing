# Reliable Event Ticketing — Business Analysis v2.0

**BA Baseline v2.0 — DECIDED_FOR_COURSE_SCOPE** · 09/12/2026. Quyết định BA được ủy quyền, không phải xác nhận của khách hàng/giảng viên. Implementation UNKNOWN; acceptance NOT_RUN.

**Start here.** This package is the decided course product requirements baseline for read-only Codex audit, not a claim of completed software. User delegated business policy choices to BA; all 18 policy choices are closed for course scope. No real stakeholder/instructor approval or test pass is claimed. Do not use real payments.

## Reading order
1. [Baseline control](00-Baseline-Control.md) — authority, definitions, precedence and cross-cutting clarifications.
2. [BRD](01-BRD.md), [PRD](02-PRD.md), [Stakeholders](02-Stakeholders.md), [scope](17-Product-Scope.md).
3. [Decision log](20-Policy-Decisions.md), [SRS](03-SRS.md), [feature catalog](18-Feature-Catalog.md), [FSD index](22-FSD-Index.md).
4. [Rules](04-Business-Rules.md), [decision tables](13-Decision-Tables.md), [states](23-State-Transitions.md), [permissions](12-Role-Permission.md), [use cases](05-Use-Cases.md), [processes](14-Business-Processes.md).
5. [Screens](09-Data-Screens.md), [data dictionary](25-Data-Dictionary.md), [validation/errors](26-Validation-Errors.md), [contract deltas](27-Contract-Delta.md).
6. [AC](06-Acceptance.md), [backlog](07-Backlog.md), [RTM](08-RTM.md), [quality protocols](24-Quality-Acceptance.md), [UAT](15-UAT-Execution.md).
7. [Scope gaps](19-Scope-Gaps.md), [change control](11-Change-Review.md), [AI evidence](10-AI-Evidence.md), [review](21-v20-Review.md).
8. [Codex audit spec](codex-handoff/01-AUDIT-SPECIFICATION.md), [read-only prompt](codex-handoff/02-AUDIT-PROMPT.md). Later implementation and verification prompts are separate and require appropriate authorization.

## Lecture 03 Lab 1 trace
| Required output (slide24) | Document / evidence |
|---|---|
| Problem brief | 01-BRD (problem, users, evidence status, outcomes, dangerous assumption) |
| Stakeholder map | 02-Stakeholders (needs/conflicts/interview plan) |
| MVP backlog | 07-Backlog + 17-Product-Scope (MoSCoW/risk/constraints) |
| Acceptance pack | 03-SRS, 06-Acceptance, 08-RTM, 24-Quality-Acceptance (planned tests and measurable scenarios) |
| AI evidence | 10-AI-Evidence (actual instruction, corrections, decisions, limitations) |

Lecture03 slide16 quality review in 21-v20-Review; slide18 traceability through BO→FR→US→AC→TC→candidate source/actual evidence after audit. Lecture04 quality scenarios and Lecture07 risk/boundary/concurrency/test portfolio inform quality pack. No official grading rubric supplied; no promised score.

## Machine-readable files
- [requirements.json](requirements.json): canonical 70 FR, 210 AC, 12 NFR and 18 decisions.
- [features.json](features.json), [machine-readable-ac.json](machine-readable-ac.json), [business-rules.json](business-rules.json), [permissions.json](permissions.json), [requirements-traceability.csv](requirements-traceability.csv). Projections; avoid editing independently.
- [gap template](codex-handoff/gap-analysis-template.json) and [schema](codex-handoff/gap-analysis.schema.json): 70×6 initial layer rows UNKNOWN, AC/NFR NOT_RUN. Not audit output.
- `python3 docs/ba/validate_baseline.py` from repository root (or `python3 validate_baseline.py` here) checks internal IDs, projection consistency, link targets, manifest and initial statuses; not application tests.

## Source snapshot and evidence
- [README.md](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/README.md)
- [docs/business-flows.md](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/docs/business-flows.md)
- [docs/database.md](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/docs/database.md)
- [docs/api/identily-service.md](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/docs/api/identily-service.md)
- [docs/api/ticketing-platform.md](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/docs/api/ticketing-platform.md)
- [docs/architecture.md](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/docs/architecture.md)
- [mobile/FEATURE-PARITY.vi.md](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/mobile/FEATURE-PARITY.vi.md)
- [AGENTS.md](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/AGENTS.md)
- [CONTRIBUTING.md](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/CONTRIBUTING.md)
- [output/evidence/vt-048/AI-Usage-Log.md](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/output/evidence/vt-048/AI-Usage-Log.md)
- [output/evidence/vt-048/verify-final.log](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/output/evidence/vt-048/verify-final.log)
- [output/evidence/vt-048/load-repeat-3.log](https://github.com/SE2026-30-2/reliable-event-ticketing/blob/cbb099ed650dd603fee5e03a798c63ebaff5377a/output/evidence/vt-048/load-repeat-3.log)
- Source commit: cbb099ed650dd603fee5e03a798c63ebaff5377a. Current repository must be inspected at audit time; these references are source context, not proof target has been implemented. Architecture/API docs may lag code. No secret credentials reproduced.
- Course source: Lecture 03 Requirements Engineering & Product Thinking slides9–24, Lecture04 slides8–11,16,20–21, Lecture07 slides5–18. Slides not redistributed.

## Integration
Replace older `docs/ba/` baseline as a unit after preserving it in Git history; don't leave obsolete v1.x documents in active BA folder. Review Git diff (documentation only). Do not delete unrelated docs. Codex first phase is read-only against this baseline.

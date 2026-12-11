# ADR-002: PostgreSQL as source of truth, transactional outbox

- Status: Proposed
- Date: 2026-12-06

## Context
Traceability (NFR-06), recoverability (NFR-12) and immutable history (LEARN-06, VIS-07, REVIEW-05) all require durable, consistent records. Publishing to Kafka and writing to the DB are two separate systems, so a crash between them causes inconsistency.

## Decision
- Every fact that matters is persisted in PostgreSQL. Kafka messages, LangGraph checkpoints and browser state are derived or transient.
- History tables are append-only: snapshots, submissions, test runs, assessment events, finding revisions, challenges, advisor decisions.
- Messages to other processes are written to an `outbox` table in the same transaction as the business change. A `relay` process publishes them (at-least-once). All consumers are idempotent using stable IDs.
- Schema changes through Alembic only.

## Consequences
- No "submission saved but never assessed" class of bugs.
- Consumers must tolerate duplicates (unique constraints on `job_id`, `run_id`, `event_id`).
- Small publish delay (poll interval about 500 ms), which is acceptable.

## Alternatives considered
- Publish directly after commit: loses messages on crash.
- Kafka as the system of record (event sourcing): powerful but too complex for the team and timeline.

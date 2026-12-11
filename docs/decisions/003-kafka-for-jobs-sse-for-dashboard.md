# ADR-003: Kafka for cross-process jobs, Postgres NOTIFY + SSE for the dashboard

- Status: Proposed
- Date: 2026-12-06

## Context
We need (a) durable work queues between api, orchestrator and sandbox-worker, and (b) live dashboard updates with replay after reconnect (VIS-01/02/08). Research Part 5.1 recommended not putting Kafka between LangGraph and the browser.

## Decision
- Kafka topics `run.commands`, `assist.requests`, `sandbox.jobs` and `sandbox.results` (+ DLQs) carry commands and jobs only. All access goes through a `MessageBus` port.
- The orchestrator writes each normalised event to `assessment_events` (per-run `seq`) in the same transaction as the state change. A trigger issues `NOTIFY`. The API holds one `LISTEN` connection per process and fans out over SSE. The first connection passes `?after=<seq>`, reconnects send `Last-Event-ID`, and the API subscribes to its hub before replaying from the table, so no event falls in between.
- Inside a run, agents communicate only through LangGraph state and edges.
- Only the API consumes `sandbox.results`. It stores results in `sandbox_jobs` and fires `NOTIFY`. Orchestrator nodes wait on the database, not on Kafka, so the right instance always sees the result and waiting survives restarts.
- Event `seq` per run comes from a counter on the run row (`UPDATE … RETURNING`). That serialises event writes per run until commit, which keeps replay gap-free.
- The orchestrator claims a run, commits the Kafka offset immediately and recovers crashed runs through DB leases, not Kafka redelivery.

## Consequences
- Dashboard ordering and replay are trivial (SQL `ORDER BY seq`).
- The event log doubles as the research dataset (EVAL-01).
- If Kafka is not required by the course and causes friction, the `MessageBus` port allows a Postgres `SKIP LOCKED` queue adapter.

## Alternatives considered
- Kafka `run.events` → API → SSE: adds consumer groups, ordering and replay problems for no benefit at our scale.
- WebSockets: bidirectional channel not needed. Advisor actions are ordinary HTTP requests.
- Polling: acceptable fallback, worse latency and load.

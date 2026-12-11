# Architecture Decision Records

One file per significant decision. Never edit an accepted ADR's decision. Supersede it with a new ADR.

| ADR | Title | Status |
| --- | --- | --- |
| [001](001-modular-monolith-plus-workers.md) | Modular monolith plus dedicated workers | Proposed |
| [002](002-postgres-source-of-truth-and-outbox.md) | PostgreSQL as source of truth, transactional outbox | Proposed |
| [003](003-kafka-for-jobs-sse-for-dashboard.md) | Kafka for cross-process jobs, Postgres NOTIFY + SSE for the dashboard | Proposed |
| [004](004-sandbox-isolation.md) | Ephemeral, network-less Docker containers for learner code | Proposed |
| [005](005-agent-roster-and-independence.md) | Agent roster, structured contracts and reviewer independence | Proposed |

Template: copy `000-template.md`.

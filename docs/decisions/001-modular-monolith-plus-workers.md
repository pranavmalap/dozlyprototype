# ADR-001: Modular monolith plus dedicated workers

- Status: Proposed
- Date: 2026-12-06

## Context
Nine-person team, one semester. Features share data heavily: a submission spans courses, workspace, submissions and assessment in one transaction, and the advisor dashboard joins runs, findings, evidence, snapshots and users. NFR-09 asks for clear responsibilities. NFR-11 asks for async assessment separated from interactive requests. Learner code must never run in the API process (EXEC-01).

## Decision
- `api` is one FastAPI application split into bounded-context modules (`identity`, `courses`, `workspace`, `submissions`, `assessment`, `review`, `progress`, `evaluation`). Each module owns its tables. Other modules use it only through its service layer.
- Separate processes only where there is a hard reason: `orchestrator` (long-running LLM workflows, different dependencies), `sandbox-worker` (Docker access, isolation from secrets), `relay` (outbox publishing).
- Shared Python contracts and state machines live in `packages/dozly-core`.

## Consequences
- One deployable for most features, simple local development, real transactions.
- Module boundaries are a team convention, so enforce them in review. Optionally add `import-linter` in CI.
- If one module later needs to scale independently, it can be extracted because its boundary already exists.

## Alternatives considered
- Microservice per feature: makes every cross-feature guarantee distributed. It needs sagas instead of transactions, API composition instead of joins, contract versioning, duplicated auth/logging/CI per service, distributed tracing and heavy local setups. Early, unstable boundaries tend to produce a "distributed monolith". Team independence for 9 people is achieved instead by module ownership (CODEOWNERS), a Postgres schema per module and `import-linter` in CI.
- Extraction criteria for later: independent scaling, different runtime/dependencies, different security boundary, or independent release by a separate team.
- Everything in the API process, including agents: violates NFR-11 and makes request latency depend on LLMs.

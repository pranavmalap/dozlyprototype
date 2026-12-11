# Dozly — System Design Document (SDD)

| | |
| --- | --- |
| Product | Dozly (DenkByte) |
| Status | Draft v0.1 — for team review |
| Based on | Official course description (OPAL, Planspiel WS26/27), lecture slides "Agent Visualization", PRD v0.2, Research Parts 0–6 |
| Coverage | [`requirements-coverage.md`](requirements-coverage.md) maps every requirement to this design |
| Decisions log | [`docs/decisions/`](../decisions/) |

> **How to read this.** Sections 1–5 are the big picture. Everyone should read them. Sections 6–18 go deep on one area each, so read the ones for your workstream. Section 20 says what we build first. Section 21 maps each **Must** requirement to the part of the design that delivers it.
>
> Most decisions come with a short **Why** so you can challenge them. If you disagree, open an ADR in `docs/decisions/` and don't just change the code.

---

## 1. Goals, scope and non-goals

### 1.1 What the system must do

1. Learners study a progressive Python course (M1–M8 → Online-Shop Backend), write code in a browser workspace, run permitted tests and submit.
2. The platform records **how** the learner worked (drafts, snapshots, test runs, submissions) as observable evidence.
3. While coding, learners get **limited live feedback** whose scope is set by a per-task policy (§6.6).
4. Learner code runs in an **isolated sandbox** that produces tool evidence (tests, coverage, lint, security scans).
5. A **multi-agent workflow** (Planner, 9 specialists, 2 independent reviewers) assesses a submission, a whole final-project codebase or a **pull request (diff)**. Agents exchange findings, request targeted verification and challenge each other.
6. Advisors watch the run live through **complementary views** (scorecard, swimlane timeline, dependency graph, disagreements, artifacts, metrics). They inspect every agent's inputs, outputs, rationale, evidence and disagreements, then **approve, modify, request more verification or selectively rerun**. Nothing reaches the learner before approval.
7. Advisors **follow each learner's progress** across the course and write individual end-of-course feedback, which leads to the certificate.
8. Every run is traceable (artifact versions in traces, recorded configurations) and reproducible enough for the **scientific evaluation**.

### 1.2 Non-goals for the university prototype

- Real payments (PAY-* are F/C). At most a static pricing page.
- Languages other than Python (COURSE-08).
- Advanced adaptive learning (SKILL-08).
- Full course authoring UI (COURSE-02 is greyed out). Courses are **seeded from files** and advisors edit tasks, tests and rubrics.
- Live integration with GitLab/GitHub merge requests. A PR is submitted as an uploaded diff or bundle (§6.7). A webhook integration is a possible extension.
- Horizontal scaling to many concurrent users. We design so scaling is *possible* (stateless API, queue-based workers) but we don't optimise for it.

### 1.3 Quality targets (from NFRs)

| Concern | Target |
| --- | --- |
| Interactive API latency (NFR-04) | p95 < 2 s for save, submit-acknowledge and page loads. Assessment runs async. |
| Isolation (NFR-02, EXEC-01/03) | No network, non-root, CPU/mem/pid/time limits, ephemeral container per job |
| Traceability (NFR-06) | Every finding → snapshot hash, rubric version, evidence, agent execution, reviewer decision |
| Recoverability (NFR-12) | Crash mid-run never loses recorded events and never releases an unapproved result |
| Accessibility (NFR-08) | WCAG 2.2 AA for essential workflows |

---

## 2. Guiding principles

These are the rules we use to settle design arguments. Each one exists because of a specific requirement.

| # | Principle | What it means in practice | Driven by |
| --- | --- | --- | --- |
| P1 | **Separation of concerns by bounded context** | Code is organised by business capability (Courses, Workspace, Assessment…), not by technical layer alone. A module owns its tables. Others reach them only through its service interface. | NFR-09 |
| P2 | **PostgreSQL is the single source of truth** | Kafka, LangGraph state and the browser are *transport* or *working memory*. If it matters later, it's in Postgres. | NFR-05/06/12, Research 5 §5.10 |
| P3 | **Immutable history, append-only facts** | Snapshots, submissions, test runs, events, finding revisions and decisions are never updated in place. Corrections are new rows. | LEARN-06, VIS-07, REVIEW-05 |
| P4 | **Observed ≠ inferred** | A pytest result is an *observation*. "This is SQL injection" is a *claim*. They live in different tables and render differently. | EXEC-06, AGENT-08 |
| P5 | **Ports and adapters** | Domain code depends on interfaces (`LLMClient`, `SandboxClient`, `MessageBus`, `BlobStore`). Swapping SAIA↔another provider or Kafka↔Postgres queue changes one adapter. | AGENT-11, research "support different providers" |
| P6 | **Explicit state machines** | Runs, agent executions, findings and assessments have enumerated states and allowed transitions, enforced in one place. | Research 5 §5.3 |
| P7 | **Idempotency everywhere a message crosses a process** | Every job and event carries a stable ID. Consumers can safely receive the same message twice. | Research 4 §4.5 |
| P8 | **Least privilege and data minimisation** | Sandbox gets no secrets and no network. LLM prompts get code and task text, not learner identity. Event payloads carry references, not full source. | NFR-02/03 |
| P9 | **Deterministic tools first, LLM second** | Run Ruff, pytest, Bandit and radon deterministically. Agents *interpret* their output. This is cheaper, more reproducible and gives better evidence. | EXEC-05, Research 6 §6.5E |
| P10 | **Human in control** | The workflow ends in `awaiting_review`. Only an advisor action releases a result. | REVIEW-04/07 |
| P11 | **Build a thin vertical slice first** | One task, end to end, before going wide. | Delivery risk |

---

## 3. System context

```mermaid
flowchart LR
  L[Learner] -->|browser| D[(Dozly)]
  A[Advisor] -->|browser| D
  AD[Administrator] -->|browser| D
  D -->|prompts: code + task, no PII| SAIA[SAIA / LLM provider]
  D -.->|optional dev traces| LS[LangSmith]
  T[Team / researchers] -->|evaluation runs, exports| D
```

| Actor | Main goals |
| --- | --- |
| Learner | Take diagnostic, follow modules, code, run tests, submit, read released feedback |
| Advisor | Configure tasks/rubrics/policies, watch assessments, inspect evidence, approve/modify/request verification |
| Administrator | Manage users, roles, activation |
| Researcher (team) | Run reference datasets under different configurations, compute metrics |

---

## 4. Architecture overview

### 4.1 Style: a modular monolith plus three workers

We do **not** build a microservice per feature. There are nine people and one semester, and our features share data heavily. One submission touches courses, workspace, submissions and assessment, all in one transaction. Splitting by feature would cost us distributed transactions (sagas), contract versioning, many deployables and harder debugging, and we'd gain nothing from it.

Nine people still get independent work through **ownership and enforced boundaries**. Each module is owned by a pair (CODEOWNERS), has its own Postgres schema, talks to other modules only through its service interface, and `import-linter` in CI blocks cross-module imports. That gives microservice-style separation without the network. A module becomes its own service only when it needs independent scaling, a different runtime or a different security boundary. The orchestrator and sandbox worker below already qualify.

We **do** split into separate processes where there's a hard reason:

| Process | Why separate | Tech |
| --- | --- | --- |
| `web` | Different runtime | React + TS + MUI, served by nginx |
| `api` | Interactive requests, auth, SSE | FastAPI (modular monolith) |
| `orchestrator` | Long-running LLM workflows must never block API requests (NFR-11). It also needs different dependencies (LangGraph, LLM SDKs). | Python, LangGraph |
| `sandbox-worker` | Talks to the Docker daemon. Must be **isolated from the DB and secrets** as much as possible. | Python + Docker SDK |
| `relay` (outbox relay) | Publishes committed outbox rows to Kafka. Tiny. | Python |
| `postgres` | Source of truth, LangGraph checkpoints, event log | PostgreSQL 16 |
| `kafka` | Cross-process commands and jobs | Apache Kafka (KRaft, single node) |

```mermaid
flowchart TB
  subgraph Browser
    WEB[React app<br/>Learner workspace + Advisor dashboard]
  end

  subgraph API["api (FastAPI modular monolith)"]
    direction TB
    R[HTTP routers + SSE]
    M1[identity] --- M2[courses]
    M2 --- M3[workspace]
    M3 --- M4[submissions]
    M4 --- M5[assessment-read]
    M5 --- M6[review]
    M6 --- M7[evaluation]
    OB[(outbox writer)]
  end

  PG[(PostgreSQL<br/>domain tables · events · outbox · checkpoints · blobs meta)]
  BLOB[(Blob store<br/>volume / MinIO)]
  RELAY[outbox relay]
  K[[Kafka<br/>run.commands · assist.requests ·<br/>sandbox.jobs · sandbox.results]]

  subgraph ORCH["orchestrator"]
    LG[LangGraph workflow<br/>Planner · 9 specialists · 2 reviewers]
    LLM[LLM gateway]
    REC[execution recorder]
  end

  subgraph SBX["sandbox-worker"]
    SW[job consumer]
    DK[[ephemeral Docker containers<br/>network=none, non-root, limits]]
  end

  WEB -- REST (cookie auth) --> R
  R -- SSE --> WEB
  API --> PG
  API --> BLOB
  OB --> PG
  PG -- poll outbox --> RELAY --> K
  K -- "run.commands, assist.requests" --> LG
  LG -- sandbox job via outbox row --> PG
  K -- sandbox.jobs --> SW --> DK
  SW -- "fetch job bundle (internal endpoint, job token)" --> R
  SW -- sandbox.results --> K
  K -- sandbox.results --> API
  PG -- job finished NOTIFY --> LG
  REC --> PG
  LLM --> SAIA[(SAIA / provider)]
  PG -- LISTEN/NOTIFY new events --> R
```

### 4.2 The three communication mechanisms (don't mix them up)

| Mechanism | Used for | Not used for |
| --- | --- | --- |
| **LangGraph state + edges** | Data flow *between agents inside one run* | Talking to other processes |
| **Kafka topics** (fed by the outbox) | *Commands and jobs between processes*: start run, run sandbox job, job result | Dashboard updates, or anything the browser reads |
| **Postgres event log + `LISTEN/NOTIFY` + SSE** | *Showing what happened* to browsers, live and on replay | Triggering work |

**Why the dashboard doesn't go through Kafka.** Research 5.1 found that putting Kafka between LangGraph and the browser adds consumer groups, ordering and replay problems for no benefit. The orchestrator writes each event to `assessment_events` **in the same transaction** as the state change. A trigger then fires `NOTIFY run_events`, the API listens and pushes over SSE. Replay after a reconnect is `SELECT … WHERE seq > :last_event_id`. (ADR-003.)

**Why Kafka at all, then.** Kafka is in the course stack, the sandbox *must* be a separate process, and runs need a durable work queue that survives restarts. All Kafka access sits behind a `MessageBus` port, so if Kafka ever blocks us we can swap in a Postgres `SKIP LOCKED` queue adapter.

### 4.3 The transactional outbox, and why it matters

Problem: the API saves a submission, then publishes `run.requested`. If the process crashes between those two steps, we end up with a submission that is never assessed, or an assessment for a submission that was rolled back.

Fix: in **one DB transaction** we insert the submission and an `outbox` row. A separate `relay` process polls unpublished outbox rows, publishes them to Kafka, then marks them published. Delivery is *at-least-once*, which is why consumers must be idempotent (P7).

```mermaid
sequenceDiagram
  participant API
  participant PG as Postgres
  participant Relay
  participant K as Kafka
  API->>PG: BEGIN · INSERT submission · INSERT outbox(run.requested) · COMMIT
  loop every 500 ms, one transaction per batch
    Relay->>PG: BEGIN · SELECT … FROM outbox WHERE published_at IS NULL<br/>ORDER BY id FOR UPDATE SKIP LOCKED LIMIT 100
    Relay->>K: produce(topic, key, payload), wait for broker ack
    Relay->>PG: UPDATE outbox SET published_at = now() · COMMIT
  end
  Note over Relay,K: crash after produce but before COMMIT → the rows are sent again (at-least-once)
```

---

## 5. Bounded contexts (modules)

Each module lives under `apps/api/app/modules/<name>/` with the same internal shape:

```text
modules/submissions/
├── router.py        # HTTP only: parse, authorize, call service, map to schema
├── schemas.py       # Pydantic request/response DTOs (API contract)
├── service.py       # use cases / business rules — no FastAPI, no SQL strings
├── repository.py    # SQLAlchemy queries for tables this module owns
├── models.py        # ORM models (owned tables)
├── policies.py      # authorization + business policies (e.g. submission limits)
└── events.py        # domain events this module emits
```

**Dependency rule:** `router → service → repository → models`. A service may call **another module's service**, but never another module's repository or models. Routers never contain business rules.

| Module | Responsibility | Owns (tables) | Must NOT |
| --- | --- | --- | --- |
| `identity` | Users, roles, sessions, course memberships, authorization helpers | users, sessions, course_memberships | know about tasks or assessments |
| `courses` | Courses, modules, lessons, tasks, task versions, tests, rubrics (with version compare), policies, prerequisites/mandatory modules, task bank, seed import | courses, modules, lessons, tasks, task_versions, task_tests, rubrics, rubric_versions, policies, module_prerequisites | run code |
| `diagnostics` | Diagnostic questions, attempts, skill profile, recommendations | diagnostic_*, skill_profiles | override mandatory modules (COURSE-09) |
| `workspace` | Drafts, autosave, snapshots, blobs, activity log, learner test-run requests, **policy-limited live feedback** | workspaces, drafts, snapshots, snapshot_files, blobs, activity_events, test_runs, hint_requests | judge quality |
| `submissions` | Submit (task, final-project codebase, **pull request/diff**), enforce limits/retry policy, create the assessment run request | submissions, attempt_counters | call LLMs |
| `execution` (shared lib) | Sandbox job contracts, result parsing into observations (used by the orchestrator) | sandbox_jobs | interpret results |
| `assessment` | Runs, agent executions, findings, evidence, challenges, **artifacts + versions**, events (**written by the orchestrator**, read by the API). Agent definitions and workflow templates. Cross-run metrics and run comparison (read side). | assessment_runs, agent_executions, findings, finding_revisions, observations, challenges, artifacts, artifact_versions, assessment_events, llm_calls, agent_definitions, workflow_templates | release results |
| `review` | Draft report, advisor decisions, modifications, verification requests, selective reruns, release, **report export** | assessment_reports, advisor_decisions, feedback_items, report_exports | change agent findings in place |
| `progress` | Module completion and gating (prerequisites, mandatory modules), milestone tracking, **learner journey for advisors**, end-of-course individual feedback, certificates (C) | progress, course_feedback, certificates | — |
| `evaluation` | Reference datasets, experiments, metrics (separate `eval` schema) | eval.* | touch learner data |

> **`assessment` is shared between api and orchestrator.** Put its ORM models and Pydantic contracts in `packages/dozly-core` (Python package installed by both). Write ownership is explicit so the two processes never fight over a row:
>
> | Table(s) | API writes | Orchestrator writes |
> | --- | --- | --- |
> | `assessment_runs` | **inserts** runs in `queued` (submission, retry, child run); **advisor transitions** (`approved`, `superseded`, `released`) | **workflow transitions** (`queued → running → awaiting_review` or `failed`), plan, lease/heartbeat |
> | `agent_executions`, `findings`, `finding_revisions`, `observations`, `challenges`, `artifacts`, `artifact_versions`, `llm_calls` | never | only writer |
> | `sandbox_jobs` | results (from `sandbox.results`), learner jobs | inserts run-scoped jobs (via outbox) |
> | `assessment_events` | advisor/review events (`advisor.*`, `report.*`, `rerun.requested`) | all workflow events |
> | `review.*` (reports, decisions, overrides, exports) | only writer | inserts the **first** draft report version |
> | `agent_definitions`, `workflow_templates` | only writer (advisor config) | reads; resolved into run config at run start |
>
> Advisor changes to a finding are stored as `review.finding_overrides`, never as a new agent revision. The UI composes "agent view" and "advisor view" side by side.

---

## 6. Key end-to-end flows

### 6.1 Learner edits, autosaves and runs tests

```mermaid
sequenceDiagram
  actor L as Learner
  participant W as Web (Monaco editor)
  participant API
  participant PG as Postgres
  participant K as Kafka
  participant S as Sandbox worker

  L->>W: types code
  W->>API: PUT /workspaces/{id}/draft (debounced 2 s, If-Match: rev 41)
  API->>PG: UPDATE draft SET files, rev=42 WHERE rev=41 (optimistic lock)
  API-->>W: 200 rev 42 ("Saved")
  L->>W: clicks "Run tests"
  W->>API: POST /workspaces/{id}/test-runs
  API->>PG: BEGIN · check test-run rate limit · snapshot from draft (content-addressed) ·<br/>INSERT sandbox_job + test_run(queued) · INSERT outbox(sandbox.jobs) · COMMIT
  API-->>W: 202 {test_run_id}
  Note over PG,K: relay publishes sandbox.jobs
  K->>S: job (snapshot ref, visible tests only, limits)
  S->>API: fetch job bundle (internal endpoint, job token)
  S->>S: run container (tar → stdin, result JSON ← stdout)
  S->>K: sandbox.results (job_id, status, observations)
  K->>API: result consumer
  API->>PG: UPDATE sandbox_job + test_run · INSERT activity_event · NOTIFY
  API-->>W: SSE test_run.completed
```

Key points:
- **Every test run creates a snapshot first.** So every result is tied to the exact code that was tested (Research 2 §6, the bold rule).
- Learners only ever run the **visible** tests (LEARN-04). Hidden tests run only during assessment.
- Optimistic locking on drafts (`If-Match`) stops two open tabs from silently overwriting each other.

### 6.2 Submission → multi-agent assessment

```mermaid
sequenceDiagram
  participant API
  participant PG
  participant K as Kafka
  participant O as Orchestrator (LangGraph)
  participant S as Sandbox worker
  participant LLM

  API->>PG: BEGIN · lock + increment attempt counter · snapshot (immutable) ·<br/>INSERT submission · INSERT assessment_run(queued, config_hash) ·<br/>INSERT outbox(run.requested) · COMMIT
  Note right of API: 202 Accepted to the browser (< 2 s)
  K->>O: run.requested(run_id)
  O->>PG: claim run: queued → running, set lease (ignore if already claimed)
  O->>PG: INSERT sandbox_job + outbox(sandbox.jobs) (full suite, coverage, ruff, bandit, radon)
  Note over PG,S: relay → Kafka → sandbox worker → sandbox.results → API writes result → NOTIFY
  PG-->>O: job finished → orchestrator converts result to observations
  O->>LLM: Planner → plan (applicable agents, dependency graph)
  par fan-out (LangGraph Send)
    O->>LLM: Correctness
    O->>LLM: Security
    O->>LLM: Test Analysis
    O->>LLM: ... other applicable specialists
  end
  O->>O: handoff router: validation requests?
  O->>PG: targeted verification job(s) via outbox (bounded, same path as above)
  par reviewers
    O->>LLM: Evidence Reviewer
    O->>LLM: Consistency Reviewer
  end
  O->>O: bounded re-verification loop (max 2 rounds)
  O->>PG: consolidated draft report · run → awaiting_review
  Note over O,PG: Every node writes agent_execution + events in its own transaction
```

### 6.3 Advisor watches live

1. `GET /runs/{id}` returns the **current state** (agents, statuses, findings summary, graph) built from tables.
2. `GET /runs/{id}/events?after=<seq>` (SSE) streams new events. On reconnect the browser sends `Last-Event-ID` and the API replays what it missed from `assessment_events`.
3. The frontend applies each event to its cached state with a reducer. If it sees a gap in `seq`, it refetches step 1.

### 6.4 Advisor review and release

```mermaid
stateDiagram-v2
  [*] --> queued: new run (submission, retry or child run)
  queued --> running: orchestrator claims (lease)
  queued --> failed: poison message (DLQ)
  running --> awaiting_review: workflow finished
  running --> failed: unrecoverable error, stalled or cancelled (evidence kept)
  awaiting_review --> approved: advisor approves (optionally with modifications)
  awaiting_review --> superseded: advisor requests verification or selective rerun (child run created)
  approved --> released: advisor releases to learner
  released --> [*]
  failed --> [*]
  superseded --> [*]
```

- **Who moves the status.** The orchestrator owns the workflow transitions (`queued → running → awaiting_review` or `failed`). The API owns the advisor transitions (`approved`, `superseded`, `released`). Every transition is a conditional update (`UPDATE … WHERE status = :expected`), so the two processes can't overwrite each other.
- A **retry** (`POST /runs/{id}/retry`) and a **child run** (§6.5) are new rows; the old run keeps its results. A retry doesn't use up a learner attempt. An orchestrator crash doesn't change the status: another instance re-claims the lease and resumes (`run.resumed`).

- **Approve** writes an `advisor_decision` row. **Modify** writes `feedback_items` overrides and *never* edits agent findings (P3).
- **Release** is the only transition that makes the report visible to the learner. Learner-facing queries filter on `status = 'released'` in the repository layer. That's REVIEW-07, enforced server-side.
- Certificates (FINAL-09) are triggered by the `released` event of a final-project assessment, through `progress`.

### 6.5 "Request additional verification" and selective rerun

There are two advisor actions here. Both create a **child run** (`parent_run_id`, a new row in `queued`). The parent's status moves to `superseded`; its findings, revisions and artifacts are never changed and stay visible (VIS-07).

1. **Request verification** (`scope = {finding_ids}`): run only verification → reviewers → consolidation for those findings, reusing the parent's observations.
2. **Selective rerun** (`scope = {agent_roles}`), e.g. after a failed agent or a prompt fix:
   1. Mark the chosen nodes for re-execution.
   2. Walk the run's dependency DAG (`assessment_runs.plan`) and add every **downstream** node (reviewers and consolidation always, plus any agent that consumed their findings).
   3. Copy outputs of all *other* nodes from the parent as `reused` (an execution row with status `reused` pointing to the source execution).
   4. Execute only the marked nodes.

The dashboard shows reused nodes greyed out with a "from run #141" link. The run comparison view (§14.2) shows what changed between parent and child.

If the **code** changed (the learner resubmitted), it is a new submission and a new full run. We never reuse results across snapshots, so an old result is never presented as an assessment of new code.

### 6.6 Limited live feedback for learners (Should)

While coding, learners get feedback within limits the advisor configures per task. The task version holds a `feedback_policy`:

```yaml
feedback_policy:
  test_results: names_and_status   # none | summary | names_and_status | with_messages
  hidden_tests: never              # hidden tests never run before submission
  lint: true                       # show Ruff warnings for the current draft
  ai_hints:
    enabled: true
    max_per_task: 3                # counted server-side in hint_requests
    style: socratic                # guide, never give the solution
  max_test_runs_per_hour: 20       # resource limit
```

- Test-run feedback (§6.1) is filtered by the API according to the policy **before** it leaves the server. The UI never receives more than allowed.
- **Hints** are a separate, small LLM call (`hint` role, not part of the assessment workflow). The API **does not call the LLM itself**, because LLM keys live only in the orchestrator (§13.3). It checks the hint limit, writes a `hint_requests` row plus an outbox message (`assist.requests` topic), and the orchestrator answers. The result reaches the learner over SSE, typically within a few seconds. It gets the task, the current draft and the latest visible test failure, and its prompt forbids complete solutions. Every hint request and response is stored and **visible to the Learning Process agent and the advisor** ("used 2 of 3 hints"), because permitted assistance is part of the observable learning process.
- Practice tasks can enable generous feedback. Graded tasks and the final project usually allow only test status.

### 6.7 Pull request review mode (final project)

The official description requires reviewing "large pull requests or even entire codebases". A run therefore has a `review_scope`:

| Scope | Input | What agents get |
| --- | --- | --- |
| `codebase` | one snapshot (ZIP upload) | whole project; Planner assigns file subsets per agent |
| `pull_request` | **base** snapshot + **head** snapshot | the diff (changed hunks) as the primary focus, plus surrounding context: whole changed files, their direct importers/importees from the import graph, and related tests |

Ways to create a PR submission:
1. **Two ZIP uploads** (base and head). Each becomes a snapshot through the normal ZIP path (§7). This is the simplest option, needs no git tooling and is the one we build first.
2. **Between two of the learner's own snapshots**, e.g. "review what changed since my last submission".
3. *(Optional extension)* a git bundle or `.patch` file. Applying patches or reading bundles needs `git` on untrusted input, so do it **inside a sandbox job** (no network, limits) that outputs the base and head file sets. Don't do it in the API process.

Diffs are computed from the two snapshot manifests (§7). Findings on unchanged lines are allowed but labelled `context` so advisors can focus on the change. The sandbox runs the test suite on **head** and, if configured, on **base** too, so agents can say "this PR broke 2 previously passing tests".

---

## 7. Code tracking and snapshots

### 7.1 Model

```mermaid
flowchart LR
  D[Draft<br/>mutable, 1 per workspace,<br/>rev counter] -- "test run / submit / manual checkpoint" --> S[Snapshot<br/>immutable, manifest_hash]
  S --> F1[snapshot_file: path → blob_sha256]
  F1 --> B[(Blob<br/>content-addressed)]
  S --> TR[test_run]
  S --> SUB[submission]
```

- **Blob**: file content stored once, keyed by `sha256(content)`. Identical files across snapshots cost nothing extra. Dev uses a Docker volume; MinIO later behind the `BlobStore` port.
- **Snapshot**: an immutable manifest `[(path, blob_sha)]`. `manifest_hash = sha256(sorted manifest)` identifies the version (LEARN-06, FINAL-02). It works like a git tree object, without needing git.
- **Draft**: what the editor autosaves (LEARN-13/14). It's mutable on purpose. We don't snapshot every keystroke (Research 2: "we do not need every keystroke").
- **Activity events**: `draft.saved` (throttled, with line-diff stats), `snapshot.created`, `test_run.*`, `submission.created`. The Learning Process agent reads these.
- **Final project upload (FINAL-01)**: a ZIP is validated (compressed and **total uncompressed** size limits plus a compression-ratio cap against zip bombs, file-count limit, no absolute paths or `..`, no symlinks, allowed extensions; extraction streams entries and aborts as soon as a limit is exceeded) and then turned into a snapshot the same way.

**Why not real git repos per learner?** Running git operations on the server adds process spawning and repo-locking problems. Content-addressed blobs plus manifests give the same guarantees with plain SQL. A diff between snapshots is computed on read.

---

## 8. Sandbox execution

### 8.1 Job contract (Kafka `sandbox.jobs`, key = `job_id`)

```json
{
  "job_id": "sbx_…",                // idempotency key, deterministic for run-scoped jobs (§10.1)
  "purpose": "learner_test_run | assessment_suite | targeted_verification",
  "snapshot_id": "snap_…",
  "image": "dozly-runner-python:3.12-v3",
  "steps": ["pytest", "coverage", "ruff", "bandit", "radon"],
  "test_bundle_id": "tb_…",        // visible-only or visible+hidden
  "extra_tests": [ { "path": "test_verify_f12.py", "blob": "sha…" } ],
  "limits": { "timeout_s": 60, "memory_mb": 512, "cpus": 1, "pids": 128 },
  "attempt": 1,
  "correlation": { "run_id": "run_…", "test_run_id": null }
}
```

### 8.2 Worker algorithm

1. Ask the internal API whether `job_id` is already finished (`GET /internal/sandbox/jobs/{job_id}`). If it is, re-publish the stored result and stop (idempotent). The worker has **no DB credentials**, so this check goes through the API.
2. Fetch the snapshot files and test bundle as a tar stream through the same **internal endpoint, scoped by a short-lived job token**.
3. `docker run` the runner image with:
   - `--network none`, `--read-only`, `--tmpfs /work:rw,size=128m`, `--tmpfs /tmp:rw,size=64m`
   - `--user 10001:10001`, `--cap-drop ALL`, `--security-opt no-new-privileges`, default seccomp
   - `--memory`, `--memory-swap` (same value), `--cpus`, `--pids-limit`
   - no environment secrets, no Docker socket, **no bind mounts at all**
   - hard wall-clock kill at `timeout_s`, plus a per-step timeout inside the runner
4. **File transfer goes through stdin/stdout, not bind mounts.** The worker runs as a container with the host's Docker socket mounted, so a path like `/tmp/job123` inside the worker does not exist on the host and `-v /tmp/job123:/work` would mount the wrong (empty) directory. Instead: start the container with `-i`, stream the job tar to **stdin**, and the runner entrypoint extracts it into `/work`, runs the steps and prints **one JSON document** (bounded size, e.g. 5 MB) with all tool results to **stdout**. Logs go to stderr and are stored truncated.
5. Parse that JSON (JUnit-derived test results, coverage, Ruff/Bandit/radon output) into a structured result (the orchestrator later stores run-scoped results as **observations**). Prove this transfer mechanism in an early S2 spike on the team's actual setup (Docker Desktop on Windows/WSL2 and the demo machine).
6. Classify the outcome (this matters, see Research 2 §5.4):

| Status | Meaning | Whose fault |
| --- | --- | --- |
| `completed` | Ran. Tests may still fail. | — |
| `timeout` / `memory_exceeded` | Limits hit | learner code (shown to learner) |
| `runtime_error` | Syntax/import error before tests | learner code |
| `infra_error` | Docker failure, image missing, worker crash | **platform**. Auto-retried, never shown as a learner mistake. |

7. Publish `sandbox.results` (the API stores it in `sandbox_jobs`; the worker has no DB access), then remove the container.

### 8.3 Honest threat model

**Result integrity (a known limitation).** Learner code runs *in the same Python process* as pytest, so a determined learner could tamper with test results: a `conftest.py`, monkeypatching `pytest`, special-casing hidden test inputs, or printing fake output. Mitigations:
- The runner uses only the instructor's pytest configuration (`-c` pointing to the runner's own config, `--rootdir` fixed, `-p no:cacheprovider`). Learner `conftest.py`, `pytest.ini`, `setup.cfg` and `pyproject.toml` test settings are **removed** before the run.
- The runner computes results itself from the JUnit XML it writes to a path the learner code isn't told about. That's an obstacle, not a guarantee.
- A static pre-check flags suspicious code (imports of `_pytest`/`pytest` internals in non-test files, `sys.modules` manipulation, reading test files). Findings go to the Security and Process Review agents and to the advisor.
- Test results are **evidence for the advisor, not an automatic grade**. Human approval stays mandatory for graded work (§6.4).

Docker with these flags is reasonable isolation for a university prototype. It is **not** a hard security boundary against kernel exploits. The sandbox worker holds Docker-daemon access, which is root-equivalent on that host, so the worker itself must run with no DB password and no LLM keys. **Hardening path (Should):** run exercise containers with gVisor (`--runtime=runsc`) on the sandbox host. Note that gVisor needs a **Linux** Docker host; it won't work on Docker Desktop for Windows, so it applies only to a Linux demo/deployment server. Document this in the report and don't claim "secure because Docker" (Research 6 §6.13).

### 8.4 Runner image

`services/sandbox-runner/images/python/Dockerfile`: pinned Python 3.12 with pinned pytest, pytest-json/junit, coverage, ruff, bandit and radon, plus approved course dependencies (FastAPI, SQLAlchemy, httpx for M7/M8) **baked into the image**. With no network there's no `pip install` at runtime. Two constraints follow and must be written into the task instructions:
- Learners can use only the **allowed dependency list** for each task. A learner `requirements.txt` is checked against it and unknown packages are reported, not installed.
- Tasks that need a database (M6, M7, Final) use **SQLite** (file in `/work` or in-memory) inside the sandbox. There's no network, so no Postgres service. The Online-Shop starter code should make the DB URL configurable so learners can still run Postgres locally. Tool versions are recorded in every result (reproducibility).

---

## 9. Multi-agent assessment system

### 9.1 Roster (resolves the PRD open decision)

Following the team comment in PRD §2.6, **Planner and reviewers are not counted** as specialists. We use **one specialist per assessment dimension**, and those are exactly the 9 dimensions on the lecture slides (correctness, maintainability, test-coverage, style-lint, architecture, documentation, performance, process-review, security). That gives **9 specialists + Planner + 2 independent reviewers = 12 roles**, which satisfies "at least 8 interacting agent roles plus independent reviewer agents" under any interpretation. A 1:1 mapping also makes the scorecard (§14.2) and per-dimension evaluation (§18) straightforward.

| Role | Kind | Applies to | Primary tool evidence |
| --- | --- | --- | --- |
| Planner | coordinator (LLM + rules) | all | task config, file tree, observations summary |
| 1 Correctness | specialist | M1–Final | pytest results, reference behaviour |
| 2 Test Analysis | specialist + **verification executor** | M1–Final | coverage, test files, can request sandbox jobs |
| 3 Security | specialist | M6–Final | Bandit, (Semgrep later), code search |
| 4 Maintainability | specialist | M3–Final | radon complexity/maintainability index, duplication |
| 5 Style & Lint | specialist (mostly tool interpretation, cheap model) | M1–Final | Ruff |
| 6 Architecture | specialist | M4, M7, M8, Final | import graph (computed), module tree |
| 7 Documentation | specialist | M4, M7, M8, Final | README presence, docstring coverage, OpenAPI |
| 8 Performance | specialist | where rubric requires | benchmark step (optional), query counting |
| 9 Process Review (Learning Process) | specialist | all graded | activity events, snapshot diffs, test-run history, hint usage |
| R1 Evidence Reviewer | independent reviewer | significant findings | cited code, observations |
| R2 Consistency Reviewer | independent reviewer | all findings + draft conclusions | the whole finding set |
| Consolidator | deterministic node (+ small LLM summary) | all | — |

Applicability comes from the **task configuration** (COURSE-10: each task declares its assessment dimensions). The Planner can narrow scope or add focus areas, but **cannot enable a dimension the task doesn't allow**. A skipped agent gets an `agent_execution` with status `skipped` and reason `not_applicable`, so it stays visible on the dashboard.

### 9.2 Agent contract: every agent is the same shape

```python
# packages/dozly-core/dozly_core/agents/contract.py
class AgentInput(BaseModel):
    run_id: str
    agent: AgentRole
    task: TaskContext                # objectives, expected behaviour, rubric criteria for this agent
    files: list[FileRef]             # paths + blob refs; loaded lazily, size-capped
    observations: list[Observation]  # tool results relevant to this agent
    upstream_findings: list[FindingRef]   # AGENT-14: findings from agents it depends on
    focus: list[str] = []            # from planner / handoff

class AgentOutput(BaseModel):
    findings: list[FindingDraft]
    handoff_requests: list[HandoffRequest] = []   # e.g. "verify F-12 with a test"
    summary: str
    rationale: str            # short explanation of what was examined and why it concluded this
    examined: list[str]       # files/observations actually inspected (inspectability)
    not_applicable_criteria: list[str] = []
```

```python
class FindingDraft(BaseModel):
    criterion_id: str                 # rubric criterion (AGENT-04)
    dimension: Dimension              # correctness | security | …
    title: str
    description: str
    kind: Literal["confirmed", "suspected", "missing_evidence", "not_applicable"]  # AGENT-08
    severity: Literal["critical", "high", "medium", "low", "info"]
    locations: list[CodeLocation]     # file, start_line, end_line — validated against snapshot (FINAL-05)
    evidence_refs: list[str]          # observation ids / code excerpts
    rationale: str                    # why this is an issue, in terms of the evidence
    recommendation: str               # actionable fix (Should: actionable findings)
    confidence: float                 # self-reported; displayed but never used for decisions
```

> **Rationale, not chain-of-thought.** The official requirement asks for inspectable *rationale*. We ask agents for an explicit, short, evidence-referencing justification as a structured field. We don't store or show hidden model reasoning. That keeps it reviewable and avoids presenting model musings as evidence (Research 5 §5.10).

An agent node always does the same four things:
1. Build `AgentInput` from state, using **only what that agent should see**.
2. Call the LLM through the gateway and ask for **structured output** validated against `AgentOutput`. Invalid JSON gets one repair retry, then the execution fails visibly (AGENT-12).
3. **Validate claims deterministically**: does the file exist in the snapshot, is the line range in bounds, does the evidence ref exist? If a location is invalid, the finding is downgraded to `missing_evidence` and flagged. This is a cheap, objective unsupported-finding check.
4. Return state updates. The recorder persists them (9.5).

### 9.3 Workflow graph

```mermaid
flowchart TD
  START([run.requested]) --> ingest[ingest<br/>load task, snapshot, policy, config]
  ingest --> tools[tool_run<br/>sandbox: full suite + analyzers]
  tools --> planner[Planner]
  planner -->|Send per applicable agent| spec{{specialists in parallel}}
  spec --> correctness & security & tests[test_analysis] & maint[maintainability] & lint[style_lint] & arch[architecture] & docs[documentation] & perf[performance] & lp[process_review]
  correctness & security & tests & maint & lint & arch & docs & perf & lp --> collect[collect + dedupe]
  collect --> route1{handoff<br/>requests?}
  route1 -->|yes, round < 2| verify[targeted verification<br/>Test Analysis writes test → sandbox]
  verify --> collect
  route1 -->|no| reviewers{{reviewers in parallel}}
  reviewers --> r1[Evidence Reviewer] & r2[Consistency Reviewer]
  r1 & r2 --> route2{challenges needing<br/>verification? round < 2}
  route2 -->|yes| reverify[targeted verification] --> rereview[re-review challenged findings] --> route2
  route2 -->|no| consolidate[consolidate<br/>resolve statuses, rubric scores, draft feedback]
  consolidate --> done([awaiting_review])
```

Some edges are dependency edges, not just parallelism. The Planner can declare that `test_analysis` needs `security`'s findings first, for example to write a targeted SQL-injection test. The Planner outputs a DAG (AGENT-15). The orchestrator runs it in topological **waves**: each wave fans out with `Send`, and the next wave starts after its dependencies finish. The dashboard graph (VIS-03) is drawn from this same DAG, stored in `assessment_runs.plan`.

*How this maps onto LangGraph:* a LangGraph graph is defined at compile time, while the Planner's DAG is only known at runtime. We bridge this with a **scheduler node**. After the Planner, `schedule` computes which planned nodes are ready (all dependencies completed), marks not-ready ones as `waiting`, and returns a list of `Send("specialist", {definition, inputs})` objects. All specialists go through one generic `specialist` node (§9.11) and route back to `schedule`, which loops until nothing is pending, then routes to `collect`. This is a standard LangGraph pattern (conditional edge returning `Send`s), and loop count is naturally bounded by the number of planned nodes. Validate the Planner's DAG before running it: only allowed roles, no cycles, no unknown dependencies. Invalid plans fall back to the task's default plan (logged as `plan.fallback`).

**Bounded loops and resource budgets (AGENT-07, "limit resource use"):** run config holds `max_verification_rounds = 2`, `max_sandbox_jobs_per_run = 10`, `max_llm_tokens_per_run` and `max_cost_per_run_eur`. The LLM gateway checks the budget **before** each call. When a budget or bound is hit, remaining optional work is skipped (`skipped: budget_exhausted`, visible on the dashboard), open items become `unresolved` and go to the advisor. The workflow never loops forever and never silently overspends.

**Waiting is a visible state.** When a node's dependencies aren't finished (for example Test Analysis waiting on Security's finding for a targeted test), its execution row is `waiting` with `waiting_on = [execution_ids]`. That gives the "waiting on a dependency" lane colour from the slides. A dependency counts as finished in any end state (completed, failed, skipped, cancelled, reused). If it failed, the waiting agent still runs without those findings and says so in its rationale, so one failed agent never blocks the run.

### 9.4 Shared state (LangGraph)

```python
class AssessmentState(TypedDict):
    run_id: str
    config: RunConfig                                  # immutable for the run
    task: TaskContext
    snapshot_id: str
    observations: Annotated[list[Observation], add]    # reducer: append
    plan: Plan | None
    findings: Annotated[list[FindingState], merge_findings]  # reducer: upsert by finding_id, append revision
    handoffs: Annotated[list[HandoffRequest], add]
    challenges: Annotated[list[Challenge], add]
    round: int
    agent_status: Annotated[dict[str, str], merge_dict]
```

- Parallel branches write to the same keys, so **every list needs a reducer**. Without one, LangGraph raises a concurrent-update error or the last writer wins.
- State holds **references and compact data**, not full file contents. Files are loaded from the blob store inside the node.
- Checkpointing: `langgraph-checkpoint-postgres` (`thread_id = run_id`). After a crash the orchestrator resumes from the last completed node (NFR-12). The checkpoint is *working memory*. The product truth is the domain tables (P2).

### 9.5 Execution recorder (cross-cutting, written once)

Every node is wrapped by a decorator, so agent authors never write persistence or event code:

```python
@recorded(role=AgentRole.SECURITY)
async def security_agent(state: AssessmentState) -> dict: ...
```

The decorator:
1. Inserts `agent_execution(status=running, attempt=n, input_ref)` and emits `agent.started`.
2. Runs the node with a timeout. Retries transient errors (LLM 429/5xx/timeout) with exponential backoff and jitter, up to 3 attempts, emitting `agent.retrying`.
3. On success, in **one transaction**: stores the output, inserts findings plus `finding_revisions`, records evidence handoffs, sets the execution to `completed`, and emits `agent.completed` and `finding.created` events (AGENT-09).
4. On failure: stores the error class and message and emits `agent.failed`. The run continues if the agent is non-critical. It fails if the agent is critical (Planner, tool_run). Partial evidence is always kept (NFR-05).

### 9.6 Independent reviewers (AGENT-06, AGENT-16)

**Independence is enforced by construction, not by prompt wording.**

- A reviewer receives the finding, the cited code, the relevant observations and the task. It does **not** receive the specialist's chain of reasoning or any "please agree" framing.
- R1 (Evidence) checks, per finding: does the evidence exist, does it support the claim, is the severity justified, is there tool corroboration?
- R2 (Consistency) checks the set as a whole: contradictions between agents (e.g. Correctness says "input validated" while Security says "unvalidated input"), duplicates, and conclusions not backed by findings.
- Output per finding: `agree | disagree | needs_verification | unresolved | escalate`, plus rationale and evidence refs. This is stored as a `challenge` and *never* overwrites the finding.
- **Reviewers don't vote** (Research 3 §3.11). Resolution rules in the Consolidator:

Rules are evaluated **top to bottom, first match wins**:

| # | Situation | Finding status |
| --- | --- | --- |
| 1 | Any reviewer `escalate` | `unresolved`, flagged `needs_human_review` |
| 2 | Tool observation directly confirms (e.g. failing targeted test) and no reviewer disagreement left unrefuted by evidence | `confirmed` |
| 3 | Targeted verification refutes the claim and no reviewer disputes the refutation | `rejected` (kept, shown struck-through) |
| 4 | Reviewers disagree with each other or with the specialist, or verification inconclusive after bounds | `unresolved` |
| 5 | Both reviewers `agree`, the Evidence Reviewer confirmed the cited code supports the claim, but no tool can verify it (typical for architecture, documentation and maintainability judgements) | `accepted` (reviewed, **not tool-verified**; labelled as such in the UI and report) |
| 6 | Anything else | `unresolved` |
| + | After rules 2–6: severity ≥ high and status not `confirmed` | also flagged `needs_human_review` |

`unresolved` and `needs_human_review` items are pinned at the top of the review screen before the advisor can approve (REVIEW-06). Without rule 5, every judgement-based finding would end up `unresolved` and the advisor would be flooded.

### 9.6.1 Rubric scoring (who computes the score?)

LLMs shouldn't silently invent grades. Each rubric criterion declares a **scoring method**, and the Consolidator applies it deterministically:

| Method | Example criterion | Score |
| --- | --- | --- |
| `tool_metric` | "Functional correctness" | from observations, e.g. `max_score × passed / total` hidden + visible tests |
| `deductions` | "Security" | `max_score − Σ severity weight` over `confirmed` and `accepted` findings in that dimension (floor 0). `unresolved` findings don't deduct but are listed for the advisor. |
| `judgement` | "Code structure" | the specialist proposes a score with a rationale. It's displayed as **AI-proposed** and must be confirmed or changed by the advisor. |

Scorecard status per dimension: `fail` if the criterion score is below the task's threshold, `attention` if there are unresolved or needs-human-review items, `n/a` if not applicable, otherwise `pass`. The advisor can override any score (stored in `review`). The final grade is always the advisor-approved version.

Optional, recommended for credibility: use a **different model or temperature** for the reviewers than for the specialists. Record that choice in the run config.

### 9.7 Handoffs (AGENT-05/13/14)

A handoff is a typed request in state, *never* a direct agent-to-agent call:

```python
class HandoffRequest(BaseModel):
    handoff_id: str
    from_agent: AgentRole
    to_agent: AgentRole            # usually TEST_ANALYSIS
    finding_id: str
    objective: str                 # "Demonstrate that name='x' OR 1=1 returns all rows"
    context_refs: list[str]
```

The router sends it to the target agent's *verification mode*. Test Analysis writes a pytest file and the orchestrator submits a `targeted_verification` sandbox job with that extra test. The resulting observation is linked back to the finding. Each handoff emits `handoff.requested` / `handoff.completed` events, which the dashboard draws as edges (VIS-03) and which feed collaboration metrics (Research 6 §6.4).

### 9.8 LLM gateway

```python
class LLMClient(Protocol):
    async def structured(self, *, prompt: PromptRef, inputs: dict,
                         schema: type[BaseModel], model: ModelRef) -> LLMResult: ...
```

- Adapters: `SAIAClient` (OpenAI-compatible endpoint, AGENT-11), plus one more for development. A `FakeLLMClient` returns recorded fixtures for tests and **replay mode**.
- **Structured output strategy:** use the provider's JSON-schema/structured-output mode if the model supports it. Otherwise put the JSON schema in the prompt, parse, validate with Pydantic and do one repair round. Which applies to SAIA's models is open decision D3. Don't assume native support.
- **Concurrency and rate limits:** a per-provider semaphore (e.g. max 4 concurrent calls) plus 429 handling with `Retry-After`. Nine specialists in parallel can otherwise trip provider rate limits and turn "parallel" into a retry storm.
- **Cost:** computed from a configurable price table (`provider, model → €/1k input/output tokens`). If the provider is free for university use, cost is recorded as 0 and token counts become the main usage metric. Budgets (§9.3) can be set in tokens or in cost.
- Every call writes an `llm_calls` row: run, execution, provider, model id, prompt id + version + hash, temperature, input/output tokens, latency, cost estimate, status. That covers cost tracking (EVAL-07) and reproducibility.
- **Redaction (NFR-03):** the gateway receives `TaskContext` and code only. Learner name, email and IDs never enter prompts. A secret-pattern scrubber masks things like `API_KEY=…` in learner code before sending. The finding still says "hardcoded secret at config.py:3", with the value masked.
- Prompts live in `services/orchestrator/prompts/<agent>/v<N>.md` with front-matter. The version and content hash are recorded per call. Prompts are code: they change by merge request.

### 9.9 Configurations for the evaluation (built in from day one)

`RunConfig.mode` selects the graph variant. All other settings stay identical, so comparisons are fair (Research 6 §6.8):

| Mode | Graph |
| --- | --- |
| `tools_only` | ingest → tool_run → rule-based findings → consolidate |
| `single_agent` | ingest → tool_run → one generalist LLM → consolidate |
| `independent` | specialists in parallel, no handoffs, no reviewers |
| `collaborative` (default) | full graph |

### 9.10 Artifacts and versions in traces (official MUST)

"Track artifact versions in traces" means more than finding revisions. Everything an agent or the workflow **produces** is an artifact, and every new state is a new immutable version:

| Artifact type | Produced by | New version when |
| --- | --- | --- |
| `plan` | Planner | initial plan; re-plan in a child run |
| `finding` | specialists | reviewer challenge resolution, advisor override (= `finding_revisions`) |
| `generated_test` | Test Analysis (verification) | test rewritten after a failed attempt |
| `tool_report` | sandbox (pytest/ruff/bandit… raw output) | never (observations are immutable) |
| `agent_output` | every agent | each attempt/rerun |
| `draft_report` | Consolidator | each (child) run |
| `report` | advisor edits (stored in `review`, shown in the artifact view) | each modification; `released` marks the final version |

Table `artifacts(id, run_id, type, logical_key)` plus `artifact_versions(artifact_id, version, content_hash, content_ref, produced_by_execution, parent_version, created_at)`.

**Every trace event references the exact artifact versions it consumed and produced** in `refs`, for example `{"consumed": ["plan@1", "finding:fnd_12@2"], "produced": ["generated_test:t_3@1"]}`. That makes evidence handoffs (AGENT-09) concrete. The dashboard's artifact view can show any version, diff two versions and jump to the event that created it. Together with the snapshot hash and the run config (§17), that's what "record configurations needed to reproduce runs" asks for.

### 9.11 Custom agent roles and workflow templates (Nice to have)

The uniform agent contract (§9.2) makes this cheap. A specialist is fully described by data:

```yaml
# agent_definitions (built-in ones are seeded; advisors may add custom ones)
key: api_design_reviewer
display_name: API Design Reviewer
dimension: architecture            # or a custom dimension added to the rubric
prompt: prompts/custom/api_design_reviewer/v1.md
tools: [import_graph, openapi]     # allowed observations
model: { provider: saia, name: <model-id>, temperature: 0.2 }
applies_when: { task_tags: [rest_api] }
depends_on: [security]
```

- One generic `specialist_node(definition)` runs any definition, so custom roles get recording, events, validation, budgets and visualization for free.
- A **workflow template** is a named, versioned `RunConfig` preset: enabled roles, reviewers on/off, budgets, models, mode. Example: `final-project-strict`, `practice-light`.
- Custom prompts are **data, not code**, so they never get access to anything beyond the contract. Templates and definitions are versioned and recorded in the run config.

---

## 10. Events and messaging

### 10.1 Kafka topics (cross-process only)

| Topic | Key | Producer → Consumer | Payload |
| --- | --- | --- | --- |
| `run.commands` | run_id | relay (from API outbox) → orchestrator | `run.requested`, `run.cancel_requested` |
| `assist.requests` | hint_request_id | relay (API outbox) → orchestrator | learner hint request (§6.6) |
| `sandbox.jobs` | job_id | relay (from API **or orchestrator** outbox rows) → sandbox-worker | job contract §8.1 |
| `sandbox.results` | job_id | sandbox-worker → API | result + raw tool output |
| `*.dlq` | same | any consumer after N failures | original + error |

- Consumer groups: `orchestrator` (`run.commands`, `assist.requests`), `sandbox-worker` (`sandbox.jobs`), `api-results` (`sandbox.results`).
- **Only the API consumes `sandbox.results`.** It writes the result to `sandbox_jobs` and fires `NOTIFY sandbox_job_done`. A waiting orchestrator node wakes up on that notification, with a DB poll every few seconds as a fallback. Why not let the orchestrator consume the topic itself: with Kafka, a message keyed by `job_id` can land on *any* orchestrator instance, not necessarily the one waiting for it. Waiting on the database works with any number of instances and survives orchestrator restarts.
- **Deterministic job IDs for run-scoped jobs:** `job_id = hash(run_id, node, scope_key, attempt)`, where `attempt` is the **sandbox job** attempt (raised only for an infra retry), not the agent execution attempt. If the orchestrator crashes while waiting and resumes from its checkpoint, it re-requests the *same* `job_id` and gets the stored result instead of running the sandbox twice.
- The orchestrator also writes its outgoing jobs through the **outbox**, same as the API. One relay publishes both.
- **Long-running work and offsets:** the orchestrator consumes `run.requested`, *claims* the run in the DB (queued → running, sets `lease_owner`, `lease_expires_at`), **commits the offset**, and only then executes the workflow. It never holds an uncommitted offset for minutes, which would exceed `max.poll.interval.ms` and trigger rebalancing. Crash recovery comes from leases (§15.2), not Kafka redelivery.
- Commit the offset **after** the DB write succeeds. Duplicates are handled by unique keys (`job_id`, `run_id`, `event_id`).
- Message envelope (shared with the DB event log):

```json
{
  "message_id": "uuid",
  "type": "sandbox.job",
  "schema_version": 1,
  "occurred_at": "2026-12-04T10:05:00Z",
  "correlation_id": "run_…",
  "causation_id": "uuid-of-message-that-caused-this",
  "payload": { }
}
```

### 10.2 Assessment event log (for dashboard, replay and research)

Table `assessment_events(run_id, seq, event_id, type, agent, occurred_at, payload jsonb, refs jsonb)` with `UNIQUE(run_id, seq)`. `seq` is assigned per run inside the writing transaction with `UPDATE assessment_runs SET last_event_seq = last_event_seq + 1 WHERE id = :run_id RETURNING last_event_seq`.

Why not `MAX(seq)+1`: parallel agents write events for the same run at the same time, and two transactions would read the same max and collide. Why not a global auto-increment ID: sequence values are handed out before commit, so transaction B can commit seq 11 before A commits seq 10. A client that already received 11 would then never see 10. The row lock on the run serialises event writes **per run until commit**, so `seq` order equals commit order and `Last-Event-ID` replay is gap-free. The lock is held only for the short event-insert transaction, so the cost is negligible at our scale.

**Why the recorder writes events itself instead of relying on LangGraph's `astream` output** (as Research 5.1 sketched): the stream only exists while the process runs. If the orchestrator crashes, streamed but unpersisted events are lost. Writing the event in the same transaction as the state change makes the event log durable and consistent by construction. LangGraph streaming is still useful for local debugging.

Initial vocabulary (normalised, framework-independent; Research 5.1 §3):

| Lifecycle | Domain |
| --- | --- |
| `run.started`, `run.resumed`, `run.completed`, `run.failed`, `run.awaiting_review` | `plan.created`, `plan.fallback` |
| `agent.waiting`, `agent.started`, `agent.progress`, `agent.retrying`, `agent.completed`, `agent.failed`, `agent.skipped`, `agent.reused` | `observation.recorded`, `finding.created`, `finding.revised` |
| `tool.started`, `tool.completed`, `tool.failed` | `handoff.requested`, `handoff.completed` |
| `budget.exhausted` | `challenge.raised`, `challenge.resolved` (disagreement opened/closed) |
| | `artifact.versioned` |
| | `advisor.decision_recorded`, `rerun.requested`, `report.released` |

Every event has `refs.consumed` / `refs.produced` artifact versions (§9.10). The timeline swimlanes are computed from `agent.*` and `tool.*` events. The disagreements view comes from `challenge.*` events.

Rules: payloads carry **references and small summaries**, never whole files or prompts. `agent.progress` messages are human-readable milestones ("Checking SQL query construction"), not log lines. Detailed logs live in `agent_executions.log_ref` and are opened on demand.

### 10.3 SSE endpoint

`GET /api/v1/runs/{run_id}/events` (`text/event-stream`):
- Authorises once at connect time (cookie session; `EventSource` can't send custom headers, which is one reason for cookie auth).
- Sends `id: <seq>` on every event. The first connection passes `?after=<seq>` (from `GET /runs/{id}`), because `EventSource` only sends `Last-Event-ID` on its automatic reconnects. A reconnect reuses the same URL, so when both are present the `Last-Event-ID` header wins.
- Order matters: **subscribe to the in-process hub first**, then replay rows with `seq` above the cursor, then stream live events, skipping any `seq` already sent. Replaying before subscribing loses an event that commits between the query and the subscription.
- Heartbeat comment every 15 s so proxies don't close the connection.
- Served **same-origin** through the reverse proxy (§13.1). nginx needs `proxy_buffering off; proxy_cache off; proxy_read_timeout 1h;` on the SSE location (or the API sets `X-Accel-Buffering: no`), otherwise nginx buffers events and the dashboard is not live.
- Implementation note: the API currently uses synchronous SQLAlchemy. The LISTEN hub uses a dedicated **async psycopg connection in autocommit mode** (`conn.notifies()`). NOTIFY payloads only carry `run_id` and `seq` (Postgres limits payloads to 8000 bytes). The SSE handler then reads the event rows from the table.
- One Postgres `LISTEN` connection per API process, fanned out in memory to subscribers. Don't open one DB connection per browser.

The same mechanism serves learners at `GET /api/v1/me/events`: test-run completion and "feedback released".

---

## 11. Data model

### 11.1 Core ERD (simplified)

```mermaid
erDiagram
  USER ||--o{ COURSE_MEMBERSHIP : has
  COURSE ||--o{ COURSE_MEMBERSHIP : has
  COURSE ||--o{ MODULE : contains
  MODULE ||--o{ TASK : contains
  TASK ||--o{ TASK_VERSION : versioned
  TASK_VERSION }o--|| RUBRIC_VERSION : uses
  TASK_VERSION ||--o{ TASK_TEST : has
  USER ||--o{ WORKSPACE : owns
  TASK ||--o{ WORKSPACE : for
  WORKSPACE ||--|| DRAFT : has
  WORKSPACE ||--o{ SNAPSHOT : creates
  SNAPSHOT ||--o{ SNAPSHOT_FILE : lists
  SNAPSHOT_FILE }o--|| BLOB : points_to
  SNAPSHOT ||--o{ TEST_RUN : tested_by
  TEST_RUN |o--|| SANDBOX_JOB : executed_by
  SNAPSHOT ||--o| SUBMISSION : submitted_as
  TASK_VERSION ||--o{ SUBMISSION : pins
  SUBMISSION ||--o{ ASSESSMENT_RUN : assessed_by
  ASSESSMENT_RUN |o--o{ ASSESSMENT_RUN : child_runs
  ASSESSMENT_RUN |o--o{ SANDBOX_JOB : runs
  ASSESSMENT_RUN ||--o{ AGENT_EXECUTION : has
  ASSESSMENT_RUN ||--o{ OBSERVATION : has
  ASSESSMENT_RUN ||--o{ ASSESSMENT_EVENT : logs
  AGENT_EXECUTION ||--o{ FINDING : produced
  AGENT_EXECUTION |o--o{ LLM_CALL : made
  FINDING ||--|{ FINDING_REVISION : history
  FINDING }o--o{ OBSERVATION : supported_by
  FINDING ||--o{ CHALLENGE : challenged_by
  ASSESSMENT_RUN ||--o| ASSESSMENT_REPORT : produces
  ASSESSMENT_REPORT ||--o{ ADVISOR_DECISION : decided_by
  ASSESSMENT_REPORT ||--o{ FEEDBACK_ITEM : contains
```

### 11.2 Table notes (the non-obvious bits)

| Table | Key columns / constraints | Notes |
| --- | --- | --- |
| `task_versions` | `task_id, version, content jsonb, published_at` | Instructions, starter code, objectives, assistance policy, attempt policy, `dimensions[]`. Publishing creates a new version and never edits one (COURSE-07). |
| `rubric_versions` | `rubric_id, version, criteria jsonb` | Criteria: `id, name, weight, max_score, dimension, evidence_required`. |
| `task_tests` | `task_version_id, visibility (visible/hidden), blob_sha` | Hidden tests are never sent to the browser. |
| `blobs` | `sha256 PK, size, storage_key` | Content lives in BlobStore. |
| `snapshots` | `id, workspace_id, manifest_hash, reason (test_run/submit/upload/manual), created_at` | Immutable. A DB trigger rejects UPDATE. |
| `test_runs` | `id, snapshot_id, sandbox_job_id, status, summary jsonb` | `UNIQUE(sandbox_job_id)`. |
| `sandbox_jobs` | `job_id PK, purpose, snapshot_id, run_id?, status, result jsonb, raw_ref, tool_versions, started_at, finished_at` | Inserted by the API (learner test runs) and the orchestrator (run-scoped jobs, via outbox). Results are written only by the API. Finishing fires `NOTIFY sandbox_job_done`. |
| `attempt_counters` | `user_id, task_id, window (day/total), count` | `SELECT … FOR UPDATE` when submitting, so concurrent double-clicks can't exceed the limit (LEARN-10). |
| `submissions` | `id, snapshot_id, task_version_id, attempt_no` | Pins the task version, which pins the rubric version (REVIEW-02). |
| `assessment_runs` | `id, submission_id, parent_run_id, mode, review_scope, base_snapshot_id, head_snapshot_id, rerun_scope, status, config jsonb, config_hash, plan jsonb, last_event_seq, lease_owner, lease_expires_at, started_at, finished_at` | `config` = models, prompt versions, tool versions, rubric version, workflow version (NFR-10). |
| `agent_executions` | `id, run_id, role, scope_key, attempt, status, waiting_on, reused_from, started_at, ended_at, input_ref, output jsonb, error jsonb, log_ref, tokens, cost` | `UNIQUE(run_id, role, scope_key, attempt)`. |
| `observations` | `id, run_id, source_tool, tool_version, kind, data jsonb, raw_ref` | **Observed facts only** (P4). |
| `findings` | `id, run_id, created_by_execution, dimension, criterion_id, current_status, needs_human_review` | Identity of the claim. |
| `finding_revisions` | `finding_id, rev, kind, severity, title, description, locations, status, changed_by_execution, reason` | Append-only (VIS-07). Written only by the orchestrator. Advisor changes go to `review.finding_overrides`. |
| `challenges` | `id, finding_id, reviewer_role, verdict, rationale, evidence_refs, next_action, resolved_by` | Disagreements (VIS-05). `next_action` (e.g. "exploit test in sandbox") is shown in the disagreements view. |
| `artifacts` / `artifact_versions` | `(artifact_id, version) PK, content_hash, content_ref, produced_by_execution, parent_version` | Artifact versioning in traces (§9.10). |
| `agent_definitions` / `workflow_templates` | `key, version, definition jsonb` | Built-in roles seeded. Custom ones added by advisors (Nice). |
| `hint_requests` | `workspace_id, snapshot_id, request, response_ref, llm_call_id` | Counted against `feedback_policy.ai_hints.max_per_task`. |
| `course_feedback` | `user_id, course_id, advisor_id, text, created_at` (append-only versions) | End-of-course individual feedback. |
| `report_exports` | `report_id, report_version, format (md/pdf/json), blob_sha` | Exports always point at a specific report version. |
| `assessment_events` | `(run_id, seq) PK, event_id UNIQUE` | Never deleted (VIS-08). |
| `advisor_decisions` | `report_id, advisor_id, action (approve/modify/request_verification/release), note, created_at` | Append-only audit (REVIEW-05). |
| `outbox` | `id, topic, key, payload, created_at, published_at` | Partial index on `published_at IS NULL`. |

**Migrations:** switch from `Base.metadata.create_all` to **Alembic now**, before the second table lands. Each module owns its migration files. The orchestrator never runs migrations; only the API does, at startup or in CI.

**IDs:** UUIDv7 (time-sortable), **generated in the application** with a small library, because PostgreSQL 16 has no built-in UUIDv7 function and the API image uses Python 3.12. Store them as the native `uuid` type. Add a `prefix_` only when rendering IDs in the API and logs (`run_…`, `snap_…`, `fnd_…`).

---

## 12. API design

### 12.1 Conventions

- The browser always calls **`/api/...` on its own origin**. nginx (Docker) and Vite (dev) proxy it to the API and **strip the `/api` prefix**. So the API itself defines routes as `/v1/...` (and `/health`), while clients see `/api/v1/...`. Interactive docs are used directly at `http://localhost:8000/docs`. Resource-oriented REST, JSON, `snake_case`.
- Long operations return **`202 Accepted`** with the resource id. The client follows progress via SSE or `GET`.
- Errors use RFC 9457 problem details: `{type, title, status, detail, code}`, where `code` is stable (`submission_limit_reached`, `draft_conflict`).
- Optimistic concurrency with `ETag`/`If-Match` on drafts and task edits.
- Cursor pagination on lists (`?cursor=&limit=`) such as findings, events and submissions.
- OpenAPI is generated by FastAPI and is **the contract** for the frontend. TS types are generated from it (`openapi-typescript`) in CI. Never hand-copy types.

### 12.2 Endpoint catalogue (initial)

| Area | Endpoints |
| --- | --- |
| Auth | `POST /auth/login`, `POST /auth/logout`, `GET /me`, `POST /auth/register` (S) |
| Admin | `GET/PATCH /admin/users/{id}` (role, active) |
| Courses | `GET /courses`, `GET /courses/{id}` (modules, lessons, progress), `GET /tasks/{id}` (current published version, learner view) |
| Authoring | `POST /tasks/{id}/versions`, `PUT /tasks/{id}/versions/{v}` (draft), `POST …/publish`, `GET/POST /rubrics`, `POST /rubrics/{id}/versions` |
| Diagnostics | `GET /diagnostics/{course_id}`, `POST /diagnostics/{id}/attempts`, `GET /me/skill-profile` |
| Workspace | `GET /tasks/{id}/workspace` (create-or-get; restores draft), `PUT /workspaces/{id}/draft`, `POST /workspaces/{id}/snapshots`, `GET /workspaces/{id}/history` |
| Test runs | `POST /workspaces/{id}/test-runs` → 202, `GET /test-runs/{id}` |
| Live feedback | `POST /workspaces/{id}/hints` (policy-limited), `GET /workspaces/{id}/feedback-policy` |
| Submissions | `POST /tasks/{id}/submissions` (from current draft) / multipart ZIP for final / **PR: base ZIP + patch, git bundle, or `{base_snapshot_id, head_snapshot_id}`**, `GET /me/submissions`, `GET /submissions/{id}` |
| Feedback (learner) | `GET /submissions/{id}/feedback` → 404 until released, `GET /me/events` (SSE: test-run results, hint answers, feedback released) |
| Assessment (advisor) | `GET /runs?course=&status=&learner=`, `GET /runs/{id}` (incl. dimension scorecard), `GET /runs/{id}/graph`, `GET /runs/{id}/timeline` (swimlanes), `GET /runs/{id}/disagreements`, `GET /runs/{id}/agents/{execution_id}` (input, output, rationale, LLM calls), `GET /runs/{id}/findings?dimension=&status=&agent=`, `GET /findings/{id}` (revisions, evidence, challenges), `GET /observations/{id}`, `GET /runs/{id}/artifacts`, `GET /artifacts/{id}/versions/{v}`, `GET /artifacts/{id}/diff?from=&to=`, `GET /snapshots/{id}/files/{path}`, `GET /snapshots/{a}/diff/{b}`, `GET /runs/{id}/events?after=&type=&agent=` (SSE) |
| Metrics | `GET /metrics/runs?course=&from=&to=` (time, tokens, cost, failures across runs), `GET /runs/compare?a=&b=` |
| Review | `GET /runs/{id}/report`, `POST /reports/{id}/decisions` (approve/modify/request_verification), `POST /runs/{id}/reruns` (`{agent_roles}` selective rerun), `POST /reports/{id}/release`, `POST /runs/{id}/retry`, `POST /reports/{id}/exports` (md/pdf/json) |
| Learner progress (advisor) | `GET /courses/{id}/learners`, `GET /courses/{id}/learners/{user_id}/journey`, `POST /courses/{id}/learners/{user_id}/feedback` |
| Agent config (Nice) | `GET/POST /agent-definitions`, `GET/POST /workflow-templates` |
| Rubrics | `GET /rubrics/{id}/versions/compare?a=&b=` |
| Evaluation | `POST /eval/experiments`, `GET /eval/experiments/{id}/metrics` (team-only role) |
| Internal | `GET /internal/sandbox/jobs/{job_id}` (status/stored result, for idempotency), `GET /internal/sandbox/jobs/{job_id}/bundle` (tar stream). Job token required. The worker calls them directly on the Compose network (`api:8000`); the public proxy doesn't route them (nginx returns 404 for `/api/internal/`). In development port 8000 is also published to the host, so the job token is the real protection; don't publish 8000 on the demo server. |

---

## 13. Security and privacy

### 13.1 Authentication

- Session-based auth with an **httpOnly, SameSite=Lax cookie** holding a signed session id (server-side `sessions` table), plus `Secure` when served over HTTPS (config flag, off for local http). Passwords use **argon2id**.
- **Same origin for browser traffic.** The web nginx proxies `/api/*` to the API container, and the Vite dev server proxies `/api` in development. The browser then talks to one origin, so cookies and `EventSource` work without cross-origin credentials. Today `apps/web/nginx.conf` has no `/api` proxy and the frontend calls `http://localhost:8000` directly; change this in S0.
- Why not JWT in localStorage: XSS could steal the token, and `EventSource` can't attach `Authorization` headers anyway.
- CSRF: SameSite=Lax plus a required `X-CSRF-Token` header (double-submit) on state-changing requests.
- Optional later: university SSO via OIDC, behind the same `identity` interface.

### 13.2 Authorization: two layers, both server-side (AUTH-03/05)

1. **Role** check (learner / advisor / admin) as a FastAPI dependency: `Depends(require_role(Role.ADVISOR))`.
2. **Resource scope** check in `policies.py`: an advisor may access a run only if they are an advisor member of that run's course, and a learner may access only their own workspaces and submissions. Every repository query for user-owned data takes the `principal` and filters on it, so you can't forget the `WHERE`.

Write a test per endpoint for "other learner gets 404" and "advisor of another course gets 404". Return 404, not 403, so we don't leak existence.

### 13.3 Data protection

- Secrets come only from env or a secret store. They never live in the repo, events, prompts or logs (NFR-03). LLM keys exist **only in the orchestrator** container.
- Structured logs (JSON) with a redaction filter for emails, tokens and cookies.
- LangSmith (if used) gets traces only in dev with synthetic data, or with input/output hiding enabled. Dozly never depends on it (Research 5.1 §6).
- Learner code is personal data under GDPR. Define retention (e.g. course end + 1 year) and an export/delete path for the admin.

### 13.4 External data flows (official Should: "document external data flows")

Everything that leaves the Dozly deployment:

| Flow | Destination | Data sent | Never sent | Control |
| --- | --- | --- | --- | --- |
| Agent LLM calls | SAIA (university model service) or configured provider | task text, rubric criteria, code excerpts (secret-scrubbed), tool observations | learner name, email, IDs, session data, other learners' code | LLM gateway is the only egress. Provider and model are recorded per call. |
| Learner hints | same provider | task text, current draft excerpt, latest visible test failure | identity, hidden tests, reference solution | `feedback_policy`, per-task hint limit |
| Developer traces (optional) | LangSmith | dev/synthetic runs only, or with input/output hiding | production learner data | disabled by default (`LANGSMITH_TRACING=false`) |
| Sandbox | none | — | — | `--network none` |

Internal flows (browser↔API, API↔Postgres/Kafka/blob store, worker↔internal bundle endpoint) stay inside the Compose network. This table belongs in the project documentation and must be updated whenever a new external integration is added.

---

## 14. Frontend architecture

Builds on the existing `apps/web` (React 19, TS, MUI, React Router).

```text
apps/web/src/
├── app/                 # providers, router, AppShell, auth guard
├── shared/              # api client (generated types), ui primitives, hooks (useSSE), theme
├── features/
│   ├── auth/
│   ├── courses/         # course map, lessons, progress (learner)
│   ├── workspace/       # Monaco editor, file tree, autosave, test panel, history
│   ├── submissions/     # submit dialog, limits, my submissions, released feedback
│   ├── diagnostics/
│   ├── authoring/       # advisor task/rubric/policy editors
│   ├── assessment/      # ← advisor dashboard
│   │   ├── AssessmentPage.tsx
│   │   ├── state/runReducer.ts        # applies SSE events to cached run state
│   │   ├── AgentStatusPanel/
│   │   ├── DependencyGraph/           # Cytoscape.js
│   │   ├── ExecutionTimeline/
│   │   ├── FindingsPanel/  EvidenceViewer/  DisagreementPanel/
│   │   └── ReviewActions/             # approve / modify / request verification / release
│   └── admin/
└── visualizations/      # (existing) shared chart wrappers if needed
```

### 14.1 Learner views

Course map (with locked/mandatory modules), lesson, workspace (editor, file tree, autosave status, test panel with policy-limited feedback, hints counter, history of snapshots and test runs), submissions with remaining attempts, released feedback, certificate.

### 14.2 Advisor views: complementary views of the same run

The official requirement asks for **complementary views** (timeline, dependency graph, artifact, others) of live execution, dependencies, status and disagreements. The slides ask to "be creative". All views share one run header and one linked selection.

**Run header (always visible):** `LIVE · run #142 · lena / final-project · 12 agents · 04:12 elapsed · €0.31 · 2 disagreements open`, plus tabs.

| View | Question it answers | Content |
| --- | --- | --- |
| **Scorecard** (landing) | "Where's the problem?" | One card per dimension (9) with status `pass / fail / attention / n/a` from rubric thresholds, finding counts by severity, open disagreements. Clicking a card answers **"WHY?"** (slide 4): it filters findings to that dimension and highlights the agent in the graph. |
| **Timeline** (swimlanes) | "Who did what, when, in parallel?" | One lane per agent **and** per tool/sandbox runner. Bars coloured `working / waiting on a dependency / retrying / failed / disagreement open`. Markers for findings, handoffs and challenges. Live "now" line. Zoom and scrub. |
| **Dependency graph** | "How is work divided, what depends on what, where did information flow?" | Cytoscape DAG from `plan` plus handoff edges (dashed) and challenge edges (orange). Node colour = status. Edge click shows which artifact versions flowed. |
| **Disagreements** | "Where do agents disagree, and what happens next?" | Thread per challenged finding: original claim, each reviewer's verdict and rationale, evidence on each side, verification results, `next_action`, resolution. Open ones on top. |
| **Artifacts** | "What was produced, and how did it change?" | Plan, findings, generated tests, tool reports, draft/final report, each with version history, diff between versions and a link to the producing event. |
| **Findings & evidence** | "Is this claim supported?" | Table with filters (dimension, severity, status, agent). Detail pane shows code at the exact snapshot (diff view for PR runs), observed evidence vs. AI claim clearly separated, rationale, recommendation. |
| **Agent inspector** | "What exactly did this agent see and say?" | Input (files examined, observations, upstream findings), structured output, rationale, LLM calls (model, prompt version, tokens, cost), attempts, errors. |
| **Metrics** | "What did this cost, and how does it compare?" | Per run: time per agent, tokens, cost, retries, failures. **Across runs**: trends per course/task/workflow template. Run comparison (parent vs. child rerun, or two modes) shows finding diff, cost and time. |
| **Review** | "What will the learner get?" | Draft report with rubric scores, unresolved items pinned on top (REVIEW-06), edit feedback, approve / request verification / selective rerun / release / export. |
| **Learner journey** | "How is this learner progressing?" | Per learner across the course: modules and tasks, attempts, test-run history, dimension trends over tasks, hint usage, released reports. Ends with the end-of-course individual feedback editor. |

Optional "creative" extra if time allows: **replay mode**, which scrubs the timeline of a finished run and re-renders graph and disagreements as of that moment (driven purely by the stored event log).

### 14.3 Frontend rules

- **Server state** goes in TanStack Query (cache, refetch, invalidation). **UI state** (selected node, open panel) goes in local or URL state. No global store until we actually need one.
- **The backend is the source of truth** (Research 5 §5.10). SSE events patch the Query cache through `runReducer`. A `seq` gap or a reconnect triggers a refetch.
- **Linked selection.** One `selected = {type, id}` lives in the URL (`?select=finding:fnd_123`). The graph, timeline and details panel all read it. Deep links work and the browser back button works.
- Evidence UI shows **observed** items (tool icon, raw output link) differently from **claims** (agent avatar, "AI-generated" label) (P4).
- Workspace autosave status is always visible: "Saving… / Saved 10:42 / Offline — changes kept locally". Use a localStorage fallback if the PUT fails (UX criterion 7).
- Accessibility: every graph interaction has a keyboard-reachable list equivalent (the findings table and agents list). Status is never conveyed by colour alone.
- Libraries: Monaco (`@monaco-editor/react`), Cytoscape.js (+ dagre layout), TanStack Query. Add ECharts only when a chart is actually required.

---

## 15. Reliability

### 15.1 State machines (enforced in `dozly-core`)

- **AssessmentRun:** see §6.4.
- **AgentExecution:** `pending → (waiting →) running → completed | failed | cancelled`; `pending` or `waiting → skipped` (not applicable, budget exhausted); `running → retrying → running` for transient LLM errors (max 3 tries in the same row); `reused` for selective reruns. Re-running an agent (crash recovery, selective rerun) creates a **new row** (`attempt+1`). End states never change again.
- **Finding status:** `proposed → under_review → (confirmed | accepted | rejected | unresolved)`, with an orthogonal `needs_human_review` flag (§9.6). Advisor overrides are stored separately in `review.finding_overrides` (see §5 write ownership), so the agent's history stays exactly as the agents produced it.

The transition function raises on an illegal move. Put a unit test on the transition table.

### 15.2 Failure taxonomy and responses (Research 4 §4.5)

| Failure | Detection | Response | Visible as |
| --- | --- | --- | --- |
| LLM timeout / 429 / 5xx | gateway | backoff 1s/2s/4s + jitter, max 3 | `agent.retrying`, then `agent.failed` |
| Malformed LLM output | Pydantic validation | 1 repair attempt with validation error, then fail | `agent.failed (invalid_output)` |
| Hallucinated location | deterministic validator | downgrade to `missing_evidence` | badge on finding |
| Sandbox infra error | worker | auto-retry once with new attempt | `tool.failed (infra)` — not blamed on learner |
| Learner timeout/OOM | worker | no retry | observation `timeout` |
| Orchestrator crash | run lease expires (`lease_expires_at` not renewed; heartbeat every 30 s) | any orchestrator instance claims the run on startup or periodic scan and resumes from the LangGraph checkpoint. Executions the dead instance left `running` are closed as `failed (interrupted)` and re-run as a new attempt; node writes and job IDs are idempotent | gap in timeline, `run.resumed` |
| Duplicate message | unique constraints | drop silently | — |
| Poison message | N failures | send to `*.dlq`, mark run failed | `run.failed (poison)` |
| Stuck run | watchdog: lease renewed but no workflow event for 15 min (e.g. hung LLM call beyond its timeout) | cancel run, mark failed, keep evidence | `run.failed (stalled)` |

### 15.3 Idempotency keys

`run_id` for runs, `job_id` for sandbox jobs, `(run_id, role, scope_key, attempt)` for executions, `event_id` for events, and a client-generated `Idempotency-Key` header for `POST /tasks/{id}/submissions` (protects against double-click).

---

## 16. Observability and cost

- **Correlation:** every log line, message and LLM call carries `correlation_id = run_id` (or `test_run_id`). One grep gives you the whole story.
- **Metrics we record anyway** (they double as EVAL-07 data): run duration, per-agent duration, sandbox duration, retries, failures by class, tokens and cost per agent and per run, SSE delivery latency (`delivered_at - occurred_at`).
- **Displayed to advisors**, per run and across runs (official Should), in the Metrics view (§14.2). Aggregations are SQL views over `agent_executions` and `llm_calls`, no extra infrastructure.
- **Developer tracing:** LangSmith optional, with `langsmith_trace_id` stored on `agent_executions` for cross-reference.
- **Health endpoints:** the existing `/health` and `/health/db`, plus orchestrator and worker liveness (consumer lag, last heartbeat) at `GET /admin/system`.

---

## 17. Versioning and reproducibility (NFR-10, Research 6 §6.11)

| Artefact | How it is versioned | Where recorded |
| --- | --- | --- |
| Learner code | snapshot `manifest_hash` | submission, run |
| Task + tests | `task_versions.version` | submission |
| Rubric | `rubric_versions.version` | task version → run config |
| Prompts | file version + sha256 | `llm_calls`, run config |
| Models | provider + exact model id + params | `llm_calls`, run config |
| Workflow | `WORKFLOW_VERSION` constant + git sha of orchestrator image + workflow template key/version | run config |
| Agent definitions | `agent_definitions.version` | run config |
| Produced artifacts | `artifact_versions` (content hash) | trace event `refs` |
| Tools | versions reported by the runner image | observations |

`config_hash = sha256(canonical_json(config))` lets the evaluation group runs that used identical settings.

**Replay mode (Nice-to-have):** `FakeLLMClient` serves the recorded `llm_calls` responses for a run, so you can re-execute the graph with no LLM cost. It's useful for demos, debugging and regression tests.

---

## 18. Evaluation architecture (EVAL-01…07)

- Separate **`eval` schema**: `eval.datasets`, `eval.reference_projects`, `eval.expected_findings` (with acceptable-match rules), `eval.experiments` (dataset × mode × config), `eval.experiment_runs` (→ `assessment_runs.id`), `eval.matches` (finding ↔ expected, matched_by human or rule), `eval.metrics`. **Never mixed** with learner grades (Research 6 §6.12).
- **Reference dataset** in `tests/evaluation/datasets/`: variants of the course tasks and the Online-Shop project with seeded defects (SQLi, hardcoded secret, missing tests, god-module, N+1 queries, missing README) plus **clean controls** to measure false positives. Each project gets a `expected.yaml` reviewed by two team members.
- **Matching rule:** an expected finding matches if `dimension` matches, the location overlaps the expected range (or the same file for project-level issues), and a human confirms the semantics on borderline cases. Document the rule *before* running experiments.
- **Runner:** `python -m dozly_eval run --dataset v1 --modes tools_only,single_agent,independent,collaborative --repeats 3`. It produces precision, recall, F1 per dimension, severity confusion matrices, unsupported-finding rate, handoff success, validation completion, cost and time.
- **Advisor study (EVAL-04):** a scripted task list (Research 6 §6.6), recorded completion/time/errors, SUS questionnaire and comprehension questions scored against the event log.

---

## 19. Repository layout and ownership

Extends the current skeleton (✱ = new):

```text
denkbyte/
├── apps/
│   ├── api/app/
│   │   ├── core/                  ✱ config, db session, security, errors, logging
│   │   ├── modules/               ✱ identity, courses, diagnostics, workspace, submissions,
│   │   │                            assessment (read), review, progress, evaluation
│   │   ├── realtime/              ✱ LISTEN/NOTIFY hub + SSE
│   │   ├── consumers/             ✱ sandbox.results consumer (all jobs → sandbox_jobs + NOTIFY)
│   │   └── migrations/            ✱ Alembic
│   └── web/                       (see §14)
├── packages/
│   ├── dozly-core/                ✱ shared Python: enums, state machines, assessment ORM models,
│   │                                message/event contracts, BlobStore port
│   └── contracts/                 ✱ generated JSON Schema + TS types from Pydantic/OpenAPI
├── services/
│   ├── orchestrator/
│   │   ├── workflows/             graph builders per mode
│   │   ├── agents/                one module per specialist
│   │   ├── reviewers/             evidence, consistency
│   │   ├── state/                 AssessmentState, reducers
│   │   ├── llm/                   ✱ gateway + adapters (saia, fake)
│   │   ├── prompts/               ✱ versioned prompt files
│   │   └── recorder/              ✱ @recorded decorator, event writer
│   ├── sandbox-runner/
│   │   ├── images/python/         ✱ runner image
│   │   └── runners/               worker: consume, run container, parse
│   └── workers/
│       └── outbox/                relay
├── content/                       ✱ seed course: M1–M8 + Final (task YAML, tests, reference solutions, rubrics)
├── tests/{integration,end-to-end,evaluation}/
└── docs/{architecture,decisions}/
```

| Workstream | Owns | Primary contract they publish |
| --- | --- | --- |
| Frontend | `apps/web` | consumes OpenAPI + event vocabulary |
| Backend/API | `apps/api`, `packages/dozly-core` (shared with Agents) | OpenAPI, DB schema, outbox messages |
| Agent system | `services/orchestrator`, `prompts/` | `AgentOutput`, event vocabulary, run config |
| Kafka & workers | `services/workers`, consumer libs | topic contracts §10.1 |
| Sandbox | `services/sandbox-runner` | job/result contract §8.1 |
| Content | `content/` | task YAML schema |
| DevOps | Compose, CI, `infra/` | `docker compose up` works for everyone |

**Contract-first rule:** a change to a shared contract (OpenAPI, message schema, event types, `AgentOutput`) needs a merge request reviewed by the consuming workstream. Contracts carry a `schema_version`.

---

## 20. Delivery plan (vertical slices)

Each slice is demoable end to end. Don't start slice N+1 until N works in `docker compose up`.

| Slice | Outcome | Requirements covered |
| --- | --- | --- |
| **S0 Foundations** | Alembic, module skeleton, auth (cookie sessions, 3 roles, seeded users), CI (lint, type check, tests), seed loader for one task (M1 Price Calculator), `/api` reverse proxy (nginx + Vite), **fix Kafka listeners in `docker-compose.yml`** (internal `kafka:19092` for containers plus `localhost:9092` for the host; today only `localhost:9092` is advertised, so other containers can't connect), spikes for D3 (SAIA) and sandbox file transfer | AUTH-01..03, NFR-09 |
| **S1 Workspace** | Learner opens M1, Monaco editor, autosave + restore, snapshots, history view | LEARN-01/02/03/12/13/14 |
| **S2 Sandbox** | Runner image, worker, outbox+relay+Kafka, "Run tests" with visible tests, result over SSE, infra vs learner errors | LEARN-04, EXEC-01..04 |
| **S3 Thin assessment** | Submit → run with **ingest, tool_run, Planner, Correctness, Test Analysis, Evidence Reviewer, consolidate**. Recorder + events. Plain run page listing agents and findings. | LEARN-06, AGENT-02/03/04/09/12, EXEC-06 |
| **S4 Advisor dashboard** | Run header, scorecard, swimlane timeline, Cytoscape graph, disagreements view, artifacts view, finding/agent inspector, linked selection | VIS-01..08, official "complementary views" + "inspectable" |
| **S5 Review loop** | Draft report, approve/modify/request verification, release gating, learner feedback view, live feedback policy for learners | REVIEW-01..07, LEARN-05/07, official "limited live feedback" |
| **S6 Full roster + collaboration** | All 9 specialists, Consistency Reviewer, handoffs + targeted verification, bounded loops and budgets, waiting state, finding statuses, selective rerun | AGENT-01/05..08/10/13..16, EXEC-05/07, official "selective reruns, limit resource use" |
| **S7 Course + final project** | M2–M8 content, ZIP upload, **PR mode (base/head diff)**, multi-file analysis (import graph), limits/retry policy, prerequisites/mandatory gating, learner journey, end-of-course feedback | COURSE-*, LEARN-08..11, FINAL-01..08, official "codebase or pull request", "follow progress of each learner" |
| **S8 Evaluation + metrics** | eval schema, dataset v1, 4 modes, metrics runner, advisor study; metrics view across runs, run comparison | EVAL-01..07, official "evaluate scientifically", "metrics across runs" |
| **S9 Should/Could/Nice** | Diagnostics + skill profile, rubric templates + version compare, filters, certificates, report export, replay mode, custom agent roles/workflow templates, pricing page | SKILL-*, REVIEW-10/11, VIS-09, FINAL-09/10, PAY-06, official Nice-to-haves |

S3 is the most important milestone. It proves every architectural seam (API → outbox → Kafka → orchestrator → sandbox → DB → SSE) with only three agents. Everything after it is widening, not redesigning.

---

## 21. Requirement traceability (Must-haves)

The complete matrix, covering official course requirements, slides and every PRD ID with priority and slice, is in [`requirements-coverage.md`](requirements-coverage.md). The table below is the short version for PRD Musts.

| Req | Delivered by |
| --- | --- |
| AUTH-03 | §13.2 two-layer authorization, principal-scoped repositories |
| COURSE-01/04/10 | `task_versions.content` (objectives, expected behaviour, assistance, dimensions), `task_tests`, `rubric_versions` |
| COURSE-03 | `content/` seed course M1–M8 → Final |
| LEARN-01..06 | §6.1, §7 (drafts, snapshots, activity, visible tests, immutable submission snapshot) |
| LEARN-05 | assistance policy in task version, enforced by API (what tests/hints are exposed) and by Consolidator (what feedback is generated) |
| LEARN-13/14 | debounced autosave + optimistic lock + restore on `GET …/workspace` |
| EXEC-01..04 | §8 sandbox |
| EXEC-05 | runner image tools: pytest, coverage, Ruff, Bandit, radon |
| EXEC-06 | `observations` vs `findings` tables, distinct UI rendering |
| AGENT-01 | §9.1 roster: 9 specialists + Planner + 2 reviewers |
| AGENT-02/15 | Planner outputs DAG, orchestrator executes waves |
| AGENT-03 | LangGraph StateGraph + Postgres checkpointer |
| AGENT-04/08 | `FindingDraft` schema (criterion, kind, severity) |
| AGENT-05/13/14 | shared state with reducers, `upstream_findings`, typed `HandoffRequest` |
| AGENT-06/16 | §9.6 independent reviewers, `challenges` |
| AGENT-07 | bounded verification rounds and job budget |
| AGENT-09/12 | `@recorded` decorator, `agent_executions`, events |
| AGENT-10 | dimensions enum + specialist per dimension |
| VIS-01..08 | §10.2–10.3 event log + SSE, §14.2 complementary views, §9.10 artifact versions, append-only revisions |
| REVIEW-01..07 | rubric version pinned via task version, §6.4 review state machine, release gating |
| FINAL-01..07 | ZIP → snapshot, import graph for Architecture agent, locations validated, reviewers, advisor decision |
| EVAL-01..05 | §18, §9.9 modes, event log retained |
| NFR-01..12 | §13, §8, §9.8 redaction, §1.3, §15, §17, §14 accessibility |

---

## 22. Open decisions and risks

| # | Item | Proposal | Owner |
| --- | --- | --- | --- |
| D1 | Agent-count interpretation (PRD open decision) | 9 specialists (one per slide dimension) + Planner + 2 reviewers (§9.1). Meets "≥ 8 + reviewers" under any interpretation. Confirm with supervisor anyway. | PO |
| D2 | Kafka mandatory by the course? | Keep it behind `MessageBus`. If not mandatory and it slows us down, use the Postgres-queue adapter. | Workers |
| D3 | SAIA capabilities (structured output / tool calling, rate limits, context size) | Spike in S0. Shapes prompt and chunking design. | Agents |
| D4 | Which assessments require approval? | Default: graded, milestone and final require approval. Practice tasks get tool-only automatic feedback. | PO + Advisor |
| D5 | Blob storage | Docker volume now, MinIO when needed | Backend |

| Risk | Impact | Mitigation |
| --- | --- | --- |
| LLM output quality/variance | wrong findings | deterministic validators, reviewers, tool-first evidence, repeats in evaluation |
| Context size on final projects | truncated analysis | Planner assigns file subsets per agent, import-graph-based chunking, per-agent file budget |
| Sandbox escape | host compromise | §8.3 flags, worker without secrets, gVisor hardening path, never on a shared university server without sign-off |
| Scope creep | nothing finished | vertical slices, S3 first, Should/Could only after S7 |
| Cost overrun | budget | token tracking per run, cheap model for Planner/Consolidator, replay mode for demos |

---

## 23. Assumptions and known limitations

Stated explicitly so nobody builds on an unspoken assumption. Each one is either verified in a spike or written into the report as a limitation.

| # | Assumption / limitation | Consequence if wrong | How we handle it |
| --- | --- | --- | --- |
| A1 | SAIA offers an OpenAI-compatible API with enough context and rate limits for ~12 calls per run | agents need chunking or fewer parallel calls | S0 spike (D3); semaphore + budgets; fake client for development |
| A2 | Docker is available on the machine that runs the sandbox, and we may mount the Docker socket into the worker | sandbox can't run | S0/S2 spike on the demo machine; get sign-off before using a shared university server |
| A3 | Course tasks can be tested **without network** and with a **fixed dependency set** (SQLite instead of Postgres in tests) | some tasks can't be graded in the sandbox | write content accordingly (§8.4) |
| A4 | Test results can be tampered with by learner code running in the same process | false passes | mitigations in §8.3; advisor approval mandatory for graded work |
| A5 | LLM outputs are non-deterministic | runs aren't exactly reproducible | record full config (§17), replay mode, repeated runs in evaluation |
| A6 | "At least 8 roles" is satisfied by 9 specialists + Planner + 2 reviewers | — | confirm with supervisor (D1) |
| A7 | PR review via uploaded base/head (not live GitLab integration) satisfies "review a pull request" | might be expected as a live integration | confirm with supervisor; webhook is a possible extension |
| A8 | The advisor study has few participants (team members or a handful of advisors) | weak statistical claims | report as a formative usability study with descriptive statistics (SUS, task success, time). Don't claim significance. Never fabricate participants (Research 6 §6.14). |
| A9 | Single-node Kafka and Postgres, one orchestrator instance in the prototype | no high availability | acceptable for the prototype; the design (leases, idempotent IDs, DB-based waiting) still works with more instances |
| A10 | Learner submissions are small (task) or moderate (final project, e.g. < 5 MB, < 300 files) | context and time limits exceeded | upload limits; Planner assigns file subsets; per-step sandbox timeouts |

## Glossary

| Term | Meaning |
| --- | --- |
| Snapshot | Immutable set of files (manifest of content hashes) identifying an exact code version |
| Observation | A fact produced by a deterministic tool (test result, lint warning) |
| Finding | An agent's claim about the code, linked to evidence. It is not automatically true. |
| Challenge | A reviewer's response to a finding (agree/disagree/needs verification…) |
| Handoff | Typed request from one agent for another to do a specific task |
| Run | One execution of the assessment workflow for a submission (children for targeted reruns) |
| Outbox | Table written in the same transaction as business data, later published to Kafka |
| Idempotent | Processing the same message twice has the same effect as once |
| Checkpoint | Saved LangGraph state after a node, used to resume after a crash |
| Artifact | Anything the workflow produces (plan, finding, generated test, report). Each change is a new immutable version referenced from trace events. |
| Selective rerun | Child run that re-executes chosen agents and their downstream dependants and reuses everything else |
| Review scope | `codebase` (whole snapshot) or `pull_request` (diff between base and head snapshots) |

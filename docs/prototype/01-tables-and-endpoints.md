# Prototype (AG-21): tables and endpoints

| | |
| --- | --- |
| Status | Proposal, waiting for OK |
| Scope | Only what the Pitch 3 demo needs. Names follow SDD §11/§12 and Nargis' `schema.sql` draft so we can grow into the full model later. |

## How it runs

- One FastAPI process. The LangGraph workflow lives in `services/orchestrator/dozly_orchestrator` and the API imports it (modular monolith, ADR-001). A submission starts the graph as a background task in the API process.
- No Kafka in the event path. Events go: LangGraph stream (`updates` + `tasks` + `custom`) -> normalizer -> `assessment.events` row -> in-process hub -> SSE. One process, so an in-memory hub is enough for now. `TODO(pranav)`: switch the hub to Postgres `LISTEN/NOTIFY` (ADR-003) once the orchestrator runs as its own worker.
- Sandbox: pytest in a subprocess, temp directory, timeout, inside the API container. Marked in code and README as a stand-in for the Docker sandbox-runner (EXEC-01/03).
- Checkpointer: `langgraph-checkpoint-postgres` on the same database (`thread_id = run_id`).
- The API image build context moves to the repo root so it can copy `services/orchestrator` in. Nothing else in Compose changes.
- Tables are created with `create_all` like today, split into Postgres schemas per module. `TODO(pranav)`: first Alembic migration after the pitch.

## Tables

IDs are UUIDs. All timestamps are `timestamptz`.

### identity / courses / progress

| Table | Columns | Notes |
| --- | --- | --- |
| `identity.users` | id, email, display_name, role (`learner`/`advisor`) | Seeded: Lena Hoffmann (learner), Dr. M. Weber (advisor), plus 3 more learners for the queue. Login is a user switch, role checked server-side (AUTH-03). |
| `courses.modules` | id, key (`M1`…`M8`, `final`), position, title, topic, mandatory | COURSE-03 |
| `courses.tasks` | id, module_id, key, title, type (`practice`/`graded`/`final`) | |
| `courses.task_versions` | id, task_id, version, rubric_version, content jsonb, starter_code, visible_tests, hidden_tests | `content` = instructions, objectives, applicable dimensions, attempt policy, rubric criteria (COURSE-01/10). Hidden tests never leave the API. |
| `progress.task_progress` | user_id, task_id, status (`started`/`passed`), started_at, passed_at | Module status is computed, not stored (learner-dashboard doc §5). M1–M5 seeded as passed. |
| `progress.skill_scores` | user_id, skill, level (0–100), source (`diagnostic`) | Seeded diagnostic result for the progress page only. |

### workspace / submissions

| Table | Columns | Notes |
| --- | --- | --- |
| `workspace.drafts` | user_id, task_id, code, rev, saved_at | Autosave with `rev` check (LEARN-13/14). |
| `workspace.test_runs` | id, user_id, task_version_id, code_sha256, status, passed, failed, results jsonb, output, started_at, finished_at | "Run tests", visible tests only (LEARN-03/04). |
| `submissions.submissions` | id, user_id, task_version_id, attempt_no, code, code_sha256, status (`queued`/`in_review`/`released`), created_at | Pins task + rubric version (NFR-06). Daily limit (3) counted from this table under a row lock on the user (LEARN-10). |

### assessment

| Table | Columns | Notes |
| --- | --- | --- |
| `assessment.runs` | id, submission_id, status (`queued`/`running`/`awaiting_advisor`/`approved`/`failed`), plan jsonb, round, config jsonb, last_event_seq, started_at, finished_at | `config` = llm provider + model (`mock` or SAIA), prompt versions, rubric version, workflow version. |
| `assessment.agent_executions` | id, run_id, agent_id (`ingest`/`planner`/`reviewer`/`verify`/`consolidate`), attempt, status, started_at, ended_at, last_progress, findings_count, output jsonb, error jsonb, log text | Status enum: `pending, running, waiting, completed, failed, skipped, cancelled, retrying`. `UNIQUE(run_id, agent_id, attempt)`. |
| `assessment.evidence` | id, run_id, kind (`test_output`/`code_snippet`/`static_check`/`verification_test`), source_tool, file, line_start, line_end, content, data jsonb, collected_by_execution, created_at | Observed facts only (EXEC-06). Immutable. |
| `assessment.findings` | id, run_id, created_by_execution, dimension, criterion_id, severity, title, claim, file, line, status, needs_human_review, created_at | `claim` is the AI interpretation. `status`: `open`/`confirmed`/`rejected`/`unresolved`/`needs_human_review`. |
| `assessment.finding_evidence` | finding_id, evidence_id, relation (`supports`/`contradicts`) | |
| `assessment.reviews` | id, run_id, finding_id, execution_id, round, verdict (`confirmed`/`rejected`/`unresolved`/`needs_human_review`/`needs_verification`), reason, evidence_ids, created_at | Append-only. Never overwrites a finding; this is the disagreement history (AGENT-06/16, VIS-05). |
| `assessment.verification_requests` | id, run_id, finding_id, requested_by (`reviewer`/`advisor`), round, test_name, test_code, status (`requested`/`running`/`completed`/`failed`), result_evidence_id, created_at, completed_at | The Reviewer's "run one more test" (AGENT-07, max 2 rounds). |
| `assessment.events` | run_id, sequence, event_id (unique), event_type, agent_id, timestamp, payload jsonb | PK `(run_id, sequence)`. `sequence` from `UPDATE runs SET last_event_seq = last_event_seq + 1 … RETURNING` (SDD §10.2). Never deleted. |

### review

| Table | Columns | Notes |
| --- | --- | --- |
| `review.reports` | id, run_id, status (`draft`/`approved`), summary, scores jsonb, approved_at, approved_by | One per run. Learner sees nothing before `approved` (REVIEW-07). |
| `review.feedback_items` | id, report_id, criterion_id, finding_id, file, line, text, original_text, fix_hint, position | `original_text` keeps the agent draft when the advisor edits. |
| `review.advisor_decisions` | id, run_id, report_id, advisor_id, action (`approve`/`modify_feedback`/`request_verification`/`retry_agent`), note, payload jsonb, created_at | Append-only audit (REVIEW-05). Each one also becomes an `advisor.decision` event. |

## Endpoints

The API defines `/v1/...`; the browser calls `/api/v1/...` through nginx/Vite (SDD §12.1). `/health` and `/health/db` stay as they are.

### Auth (AUTH-03)

| Method | Path | What |
| --- | --- | --- |
| GET | `/v1/auth/demo-users` | Users for the login switch |
| POST | `/v1/auth/login` | `{user_id}` -> signed session cookie |
| POST | `/v1/auth/logout` | |
| GET | `/v1/me` | Current user and role |

### Learner (403 for advisors and vice versa)

| Method | Path | What |
| --- | --- | --- |
| GET | `/v1/course` | Modules with computed `done`/`current`/`locked`, mandatory flag, task keys |
| GET | `/v1/tasks/{task_key}` | Current version, learner view: instructions, objectives, starter code, visible tests |
| GET / PUT | `/v1/tasks/{task_key}/draft` | Autosave. PUT sends `rev`; 409 on conflict |
| POST | `/v1/tasks/{task_key}/test-runs` | Runs visible tests in the sandbox, returns the result (few seconds, synchronous) |
| GET | `/v1/tasks/{task_key}/attempts` | `{used, limit, window: "day"}` |
| POST | `/v1/tasks/{task_key}/submissions` | 202 `{submission_id, run_id}`; starts the assessment |
| GET | `/v1/me/submissions` | History with status |
| GET | `/v1/submissions/{id}/feedback` | 404 until the advisor approves; then feedback per criterion with line links and a practice task |
| GET | `/v1/me/progress` | Modules done, submissions, skill profile |

### Advisor

| Method | Path | What |
| --- | --- | --- |
| GET | `/v1/runs?status=` | Queue, oldest first |
| GET | `/v1/runs/{run_id}` | Snapshot for page load: header, agents, graph (real + planned nodes), findings with evidence, reviews, verifications, report, `last_event_seq` |
| GET | `/v1/runs/{run_id}/events?after=` | SSE stream, `id: <sequence>`, replays from `after` / `Last-Event-ID`, heartbeat every 15 s |
| GET | `/v1/runs/{run_id}/logs` | Raw technical log per agent execution ("Show raw logs") |
| GET | `/v1/findings/{finding_id}` | Finding with evidence, reviews and verification history |
| POST | `/v1/runs/{run_id}/decisions` | `{action: approve \| modify_feedback \| request_verification, ...}` |
| POST | `/v1/runs/{run_id}/retry` | `{agent_id}`; retries a failed agent, recorded as `retry_agent` |

### Seed

`docker compose exec api python -m app.seed` (and `make seed` wrapping it) drops and recreates the demo data: course, users, M1–M5 history, Lena's M6 starter, one finished assessment for another learner (retry on the Reviewer, one rejected finding, one confirmed) and two other queue entries.

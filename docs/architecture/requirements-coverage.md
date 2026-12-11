# Dozly — Requirements Coverage Matrix

Maps **every** requirement to where the design satisfies it and in which delivery slice it gets built. If a row has no design reference, it's a gap. Fix the design before writing code for it.

Sources:
- **OFF**: official course description "Multi-Agents: Self-Learning Platform" (OPAL, Planspiel Web Engineering WS26/27). **This is what we're graded against.**
- **SLD**: lecture slides "Agent Visualization: Self-Learning Platform"
- **PRD**: Dozly PRD v0.2
- Design refs (§) point to [`system-design.md`](system-design.md). Slices S0–S9 are defined in §20.

Status: ✅ designed · ➖ deliberately out of scope (documented)

Coverage assumes the items in [§23 Assumptions and known limitations](system-design.md#23-assumptions-and-known-limitations) hold. A1 (SAIA capabilities), A2 (Docker on the demo machine), A6 (agent count) and A7 (PR via upload) must be confirmed early, because they could change how a MUST is delivered.

---

## 1. Official course requirements (graded)

### 1.1 General

| # | Requirement (verbatim) | Prio | Design | Slice | How we demonstrate it |
| --- | --- | --- | --- | --- | --- |
| OFF-G1 | Provide a persistent workspace from input to human-reviewed outcome, using at least 8 interacting agent roles plus independent reviewer agents. Parallel agents must collaborate, not merely run independent prompts. | MUST | §6.1–6.4 end-to-end flow; §2 P2 persistence; §9.1 9 specialists + Planner + 2 reviewers; §9.3 DAG with dependency waves; §9.4 shared state; §9.7 handoffs; §9.6 reviewers | S3, S6 | Live run where Security raises SQLi → handoff to Test Analysis → targeted sandbox test → Reviewer challenge → resolution → advisor approves → learner sees feedback. Evaluation Exp. 2 shows collaboration vs. `independent` mode. |
| OFF-G2 | Visualize live execution, dependencies, status, and disagreements through complementary views, such as a timeline, dependency graph, artifact, or other views. | MUST | §14.2 scorecard, swimlane timeline, dependency graph, disagreements, artifacts, metrics; §10.3 SSE live updates; §15.1 status model incl. `waiting` | S4 | Advisor follows a running assessment, switches views with selection preserved, sees "waiting on dependency" and "disagreement open" states live. |
| OFF-G3 | Make inputs, outputs, evidence, rationale, and disagreements inspectable. Track artifact versions in traces and record configurations needed to reproduce runs. | MUST | §9.2 `AgentInput`/`AgentOutput` with `rationale`, `examined`; §9.5 recorder stores input/output; §2 P4 observations vs. claims; §9.10 artifacts + versions referenced in event `refs`; §17 run config (models, prompts, tools, rubric, workflow, snapshot hash) | S3, S4, S6 | Agent inspector shows exactly what an agent saw and produced. Artifact view diffs finding v1 vs. v2 and links to the challenge event that caused v2. Run config page shows everything needed to reproduce. |
| OFF-G4 | Evaluate result quality and users' ability to understand and control the workflow through meaningful scientific methods. | MUST | §18 eval schema, reference dataset with seeded defects + clean controls, precision/recall/F1, severity agreement, unsupported-finding rate; §9.9 baselines (`tools_only`, `single_agent`, `independent`, `collaborative`); advisor study with tasks, completion/time/errors, SUS, comprehension questions | S8 | Evaluation chapter with research questions RQ1–RQ4 (Research Part 6 §6.8), results and limitations. |
| OFF-G5 | Handle failures visibly and limit resource use; enable selective reruns. | SHOULD | §15.2 failure taxonomy, `agent.failed`/`tool.failed` events, infra vs. learner errors (§8.2); §8.2 sandbox limits; §9.3 LLM token/cost budgets and bounded loops; §6.5 selective rerun with downstream invalidation and `reused` nodes | S2, S6 | Kill the LLM provider mid-run: agent shows retrying → failed. Advisor reruns only that agent. Graph shows reused nodes. |
| OFF-G6 | Protect credentials, document external data flows, and sandbox execution. | SHOULD | §13.3 secrets only in env, LLM keys only in orchestrator, log redaction; §9.8 prompt redaction and secret scrubbing; **§13.4 external data flow table**; §8 sandbox + honest threat model | S0, S2 | Data-flow table in the report; `docker inspect` of a job container showing network none / non-root / limits. |
| OFF-G7 | Display operational metrics, such as time, usage, and cost, including across multiple runs. | SHOULD | §9.8 `llm_calls` (tokens, cost); §11.2 per-execution tokens/cost; §16; §14.2 Metrics view per run and across runs, plus run comparison | S8 | Metrics view: cost/time per agent for one run, trend across all runs of a task, comparison of two modes. |
| OFF-G8 | Support pluggable model providers. | SHOULD | §9.8 `LLMClient` port with SAIA, second provider and fake adapters; per-agent model in run config | S3 | Same run executed with two providers. Provider is visible in the agent inspector. |
| OFF-G9 | Support user-defined custom agent roles or workflow templates. | NICE | §9.11 `agent_definitions`, generic specialist node, `workflow_templates` | S9 | Advisor adds an "API Design Reviewer". It appears in graph and timeline with no code change. |
| OFF-G10 | Replay recorded runs without model calls. | NICE | §17 replay mode (`FakeLLMClient` from `llm_calls`); §14.2 timeline replay from event log | S9 | Replay run #142 with zero tokens spent. |
| OFF-G11 | Export summary reports. | NICE | §5 `review` module, `report_exports` (md/pdf/json) pinned to a report version; §12 `POST /reports/{id}/exports` | S9 | Download the PDF/Markdown report of an approved assessment. |

### 1.2 Self-learning tasks

| # | Requirement | Prio | Design | Slice |
| --- | --- | --- | --- | --- |
| OFF-S1 | Support asynchronous coding sessions with configurable tasks, tests, rubrics, and permitted assistance. | MUST | §7 drafts/snapshots persist across sessions; §11.2 `task_versions` (instructions, starter code, objectives, assistance and feedback policy), `task_tests` visible/hidden, `rubric_versions` | S0, S1 |
| OFF-S2 | Capture code changes, test runs, and submissions (not just the final code) and execute learner code in a sandboxed environment. | MUST | §6.1 every test run snapshots first; §7 activity events, snapshot diffs; §8 sandbox | S1, S2 |
| OFF-S3 | Provide limited live feedback for learners, based on a configurable policy. | SHOULD | **§6.6** `feedback_policy` (test detail level, lint, AI hint limit, run rate limit), server-side filtering, hint usage visible to advisor and Process Review agent | S5 |
| OFF-S4 | Offer a reusable task bank with comparable rubric versions. | NICE | §5 `courses` task bank and seed content; `rubric_versions` + `GET /rubrics/{id}/versions/compare`; every run pins rubric version, so scores are comparable per version | S7, S9 |

### 1.3 Final project

| # | Requirement | Prio | Design | Slice |
| --- | --- | --- | --- | --- |
| OFF-F1 | Review an entire codebase or a pull request in context using distinct perspectives, such as security, correctness, and maintainability. | MUST | **§6.7** `review_scope = codebase | pull_request` (base/head snapshots, diff + import-graph context); §7 ZIP ingestion; §9.1 distinct specialist perspectives; Planner file assignment for large projects (§22 risk) | S7 |
| OFF-F2 | Support agent assessments with evidence from tests, linters, or other analysis tools. | MUST | §8.4 runner image (pytest, coverage, Ruff, Bandit, radon); §2 P9 tools first; `observations` linked to findings | S2, S3 |
| OFF-F3 | Produce actionable findings linked to relevant code and evidence. | SHOULD | §9.2 `FindingDraft.locations` (validated against snapshot), `evidence_refs`, `rationale`, `recommendation`; §14.2 findings view shows code at exact snapshot / PR diff | S3, S4 |

### 1.4 Goal text (implied requirements)

| Statement in the goal | Design |
| --- | --- |
| "learners … receive certificates" | §6.4 release → `progress` → certificate (FINAL-09/10) |
| "advisors can follow parallel activities" | §14.2 swimlane timeline |
| "inspect handoffs and dependencies" | §9.7 handoff events, §14.2 graph edges with artifact versions |
| "explore disagreements between agents" | §9.6 challenges, §14.2 disagreements view |
| "assess solution correctness, code quality, and the learner's observable problem-solving process" | §9.1 Correctness, Maintainability, Style, Process Review |
| "reviewer agents challenge their findings" | §9.6 |
| "follow the progress of each learner … individual feedback at the end of the course" | §14.2 learner journey view, `course_feedback` (§11.2) |
| "review large pull requests or even entire codebases" | §6.7 |
| "how agents divide tasks, exchange findings, and review each other's conclusions" | Planner DAG (§9.3), shared state + handoffs (§9.4, §9.7), reviewers (§9.6), all visualized (§14.2) |

---

## 2. Lecture slides

| Slide | Content | Design |
| --- | --- | --- |
| 02 | Task bank → coding sessions → agent assessment → individual feedback; final project → agent assessment → advisor review → certificate | §6.1–6.4, §7, §6.7 |
| 03–04 | Per-dimension PASS/FAIL (9 dimensions) and "WHY?" | §9.1 one specialist per dimension; §14.2 scorecard with drill-down |
| 05 | Learner / Automation / Advisor swimlanes: limited feedback, task submission, agent report, review report, individual feedback | §6.1, §6.6, §6.2, §6.4 |
| 06 | Input (PR / codebase) → planner → specialists → reviewers → documentation & findings | §6.7, §9.3 |
| 07 | Advisor view: run header, timeline lanes incl. sandbox-runner, states working / waiting on a dependency / disagreement open, dependency graph, open-disagreement card with "next" step. "Be creative." | §14.2 run header, swimlanes (agents + tools), `waiting` state (§15.1), disagreements with `next_action` (§11.2), creative extra: replay scrubbing |
| 08 | Minimal requirements: collaborating agents, visualize work & decisions, inspectable, evaluate scientifically, async coding, code documentation & sandbox, review codebase or PR, evidence-backed assessments | OFF-G1, G2, G3, G4, S1, S2, F1, F2 above |

---

## 3. PRD requirements

| ID | Prio | Design | Slice |
| --- | --- | --- | --- |
| AUTH-01 | S | §13.1 cookie sessions, register/login | S0 |
| AUTH-02 | S | 3 roles, §13.2 | S0 |
| AUTH-03 | M | §13.2 role + resource scope, principal-scoped repositories, 404 tests | S0 |
| AUTH-04 | S | `/admin/users` | S0 |
| AUTH-05 | S | course memberships, §13.2 | S0 |
| COURSE-01 | M | task versions with instructions, starter code, tests, criteria | S0 |
| COURSE-02 | S (grey) | ➖ seeded from files; task/rubric editing only (§1.2) | — |
| COURSE-03 | M | `content/` M1–M8 → Final | S0, S7 |
| COURSE-04 | M | objectives, expected behaviour, assistance policy in task version | S0 |
| COURSE-05 | S | task `type`: practice/graded/milestone/final | S0 |
| COURSE-06 | S | `module_prerequisites`, `progress` gating | S7 |
| COURSE-07 | S | task/rubric versions immutable | S0 |
| COURSE-08 | F | ➖ Python only | — |
| COURSE-09 | S | `progress` enforces mandatory modules regardless of diagnostic | S7 |
| COURSE-10 | M | task `dimensions[]`, rubric criteria with dimension and evidence requirement, Planner bounded by them (§9.1) | S3 |
| COURSE-11 | S | seed task bank + rubric templates | S9 |
| SKILL-01..05 | S | `diagnostics` module | S9 |
| SKILL-06/07 | C | skill profile updated from released assessments | S9 |
| SKILL-08 | F (grey) | ➖ | — |
| LEARN-01 | M | course/lesson/task views | S1 |
| LEARN-02 | M | workspace, submit | S1, S3 |
| LEARN-03 | M | activity events, snapshots, test runs | S1, S2 |
| LEARN-04 | M | visible tests in sandbox | S2 |
| LEARN-05 | M | assistance/feedback policy enforced server-side (§6.6) | S5 |
| LEARN-06 | M | immutable snapshot per submission | S3 |
| LEARN-07 | S | my submissions + released feedback | S5 |
| LEARN-08/10/11 | S | attempt policy, `attempt_counters`, remedial/retry policy | S7 |
| LEARN-09 | S | progress overview | S7 |
| LEARN-12/13/14 | S/M/M | draft autosave + restore (§6.1, §7) | S1 |
| EXEC-01..04 | M | §8 | S2 |
| EXEC-05 | M | runner image tools | S2 |
| EXEC-06 | M | observations vs. findings | S3 |
| EXEC-07 | S | handoffs → targeted verification jobs | S6 |
| AGENT-01 | M | 9 specialists + Planner + 2 reviewers | S6 |
| AGENT-02/15 | M | Planner DAG | S3 |
| AGENT-03 | M | LangGraph + Postgres checkpointer | S3 |
| AGENT-04/08 | M | `FindingDraft` | S3 |
| AGENT-05 (grey)/13/14 | M | shared state, upstream findings, handoffs | S6 |
| AGENT-06/16 | M | §9.6 | S3 (R1), S6 (R2) |
| AGENT-07 | M | bounded loops + budgets | S6 |
| AGENT-09/12 | M | recorder, events, artifact refs | S3 |
| AGENT-10 | M | 9 dimensions | S6 |
| AGENT-11 | S | SAIA adapter | S3 |
| VIS-01..08 | M | §10, §14.2, §9.10 | S4 |
| VIS-09 | S | filters on findings/events | S9 |
| REVIEW-01/02 | M | rubric selected per task version, pinned per run | S0, S3 |
| REVIEW-03 | M | Consolidator draft report | S3 |
| REVIEW-04/05 | M | decisions, modifications, verification requests (append-only) | S5 |
| REVIEW-06 | M | unresolved items pinned before decision | S5 |
| REVIEW-07 | M | release gating in repository layer | S5 |
| REVIEW-08 | S | actionable feedback items | S5 |
| REVIEW-09 | S | learner journey + history | S7 |
| REVIEW-10/11 | S | rubric templates, reuse | S9 |
| FINAL-01..07 | M | §6.7, §7, §9 | S7 |
| FINAL-08 | S | milestone tracking in `progress` | S7 |
| FINAL-09/10 | C | certificate on release | S9 |
| PAY-01..05 | F | ➖ | — |
| PAY-06 | C | static pricing page | S9 |
| EVAL-01..05 | M | §18 | S8 |
| EVAL-06/07 | S | baseline modes; time/cost/failures recorded | S8 |
| NFR-01..12 | — | §1.3, §8, §9.8, §13, §14.3, §15, §17 | all |

---

## 4. Priorities if time runs short

Never cut an **OFF MUST** (G1–G4, S1, S2, F1, F2). Cut in this order:
1. PRD Could/Future and official Nice (custom roles, replay, export), keeping the hooks in the design
2. Diagnostics/skill profile (PRD S, not in the official description)
3. Performance specialist depth (keep the agent; it can mostly report `not_applicable` outside the final project)
4. Second LLM provider (keep the port; one adapter plus the fake one still demonstrates pluggability)

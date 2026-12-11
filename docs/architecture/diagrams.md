# Dozly: Diagram Set

> Companion to [system-design.md](system-design.md). Every diagram here is **diagram-as-code** (Mermaid). It renders directly in GitLab, GitHub and the VS Code Markdown preview (install the extension *"Markdown Preview Mermaid Support"*). Change a diagram in the same merge request as the code it describes.

---

## 0. Which diagrams matter, and why

A diagram answers **one question for one audience at one zoom level**. Don't try to put everything in one picture. These are the diagrams a team actually uses, grouped by the question they answer:

| # | Diagram | Family | Question it answers | Main audience | Update when… |
| --- | --- | --- | --- | --- | --- |
| 1 | System context | C4 level 1 | Who uses Dozly, and what external systems does it talk to? | everyone, examiners | a new actor or external system appears |
| 2 | Use case diagram | UML (behaviour) | What can each actor do? | everyone, product/PRD | a feature is added or cut |
| 3–4 | User flows | UX | Which screens does a learner/advisor pass through, and where do they decide? | frontend, UX, testers | the navigation changes |
| 5 | Container diagram | C4 level 2 | Which processes run, and how do they communicate? | all developers | a process or channel is added |
| 6 | Component diagram | C4 level 3 | What modules are inside the API, and which call which? | backend | a module or dependency rule changes |
| 7–9 | Sequence diagrams | UML (interaction) | In what order do things happen across processes for one use case? | the people building that flow | the flow changes |
| 10 | Activity diagram | UML (behaviour) | What steps does the agent workflow take, with branches and loops? | agent team | the graph changes |
| 11 | State machine diagrams | UML (behaviour) | What states can a run/agent/finding be in, and which moves are legal? | backend, frontend, testers | a status is added |
| 12 | Class diagram | UML (structure) | What shape do the core contracts have? | agent + API team | a contract changes |
| 13 | ER diagram | Data | What is stored and how is it related? | backend | a migration changes tables |
| 14 | Deployment diagram | UML / C4 deployment | Where does each thing run (containers, ports, volumes)? | DevOps, everyone running it locally | compose changes |
| 15 | Ownership map | Team | Who owns which part, and which contract connects the parts? | the whole team | people or parts change |

**The minimum set** if you're short on time: **1, 5, 8, 11, 13**. Those five let a new teammate explain the whole system on a whiteboard.

**How to read them in order** (the "zoom in" path): 1 → 2 → 3/4 → 5 → 6 → 8 → 10 → 11 → 13. Start wide and only zoom in on the part you're working on.

### Conventions used in all diagrams

- **One zoom level per diagram.** Don't mix processes (containers) with classes.
- **Label every arrow** with what moves and, between processes, the protocol (`REST`, `SSE`, `Kafka: sandbox.jobs`).
- **Arrows point the way data or commands move.** When that isn't who starts the call, the label says so ("worker pulls").
- **Dashed arrow** = live stream, optional or planned (the label says which). In the use case diagram, dashed arrows are UML `«include»`/`«extend»`.
- Names match the design doc exactly (`assessment_runs`, `run.requested`, `awaiting_review`), and the code must use the same names. A diagram that uses different names than the code is worse than no diagram.

---

## 1. System context (C4 level 1)

The whole system is one box. This is the "elevator pitch" picture.

```mermaid
flowchart LR
  L(["👩‍🎓 Learner"])
  A(["👨‍🏫 Advisor"])
  AD(["🛠 Administrator"])
  R(["🔬 Researcher (team)"])

  D["<b>Dozly</b><br/>Self-learning platform with<br/>multi-agent code assessment"]

  LLM[("SAIA / LLM provider<br/><i>external</i>")]
  LS[("LangSmith<br/><i>external, optional, dev only</i>")]

  L -- "learns, codes, runs tests, submits,<br/>reads released feedback" --> D
  A -- "configures tasks and rubrics, watches runs,<br/>reviews, approves, releases" --> D
  AD -- "manages users and roles" --> D
  R -- "runs evaluation experiments,<br/>exports metrics" --> D
  D -- "prompts: code + task, no personal data<br/>HTTPS" --> LLM
  D -.->|"traces (dev only)"| LS
```

---

## 2. Use case diagram (UML)

Mermaid has no native use case notation, so actors are drawn as stadium nodes and use cases as rounded boxes inside the system boundary. Actors are always **outside** the system: the people on the left, the external LLM provider (a *secondary* actor that the system calls) on the right. The agent system is part of Dozly, so it is not an actor.

`«include»` means "always also does" (arrow from the base use case to the included one). `«extend»` means "optionally adds" (arrow from the extension to the base use case). *Submit* includes *Assess submission* because every submission starts an assessment, even though the assessment finishes later.

```mermaid
flowchart LR
  L(["Learner"])
  A(["Advisor"])
  R(["Researcher (team)"])
  AD(["Administrator"])
  LLM(["LLM provider (SAIA)<br/><i>external system</i>"])

  subgraph Dozly["Dozly system boundary"]
    direction TB
    UC1(["Take diagnostic"])
    UC2(["Follow course modules"])
    UC3(["Edit code in workspace"])
    UC4(["Run visible tests"])
    UC5(["Request AI hint"])
    UC6(["Submit task / final project"])
    UC7(["Read released feedback"])
    UC8(["Configure task, rubric, policy"])
    UC9(["Watch assessment live"])
    UC10(["Inspect findings and evidence"])
    UC11(["Request verification / selective rerun"])
    UC12(["Approve, modify, release report"])
    UC13(["Follow learner journey"])
    UC15(["Assess submission<br/>(multi-agent run)"])
    UC16(["Create snapshot"])
    UC17(["Run evaluation experiments"])
    UC14(["Manage users and roles"])
  end

  L --- UC1 & UC2 & UC3 & UC4 & UC5 & UC6 & UC7
  A --- UC8 & UC9 & UC10 & UC11 & UC12 & UC13
  R --- UC17
  AD --- UC14
  UC15 --- LLM
  UC5 --- LLM

  UC4 -.->|"«include»"| UC16
  UC6 -.->|"«include»"| UC16
  UC6 -.->|"«include»"| UC15
  UC5 -.->|"«extend»"| UC3
  UC11 -.->|"«include»"| UC15
  UC17 -.->|"«include»"| UC15
```

---

## 3. User flow: Learner

A user flow shows **screens (boxes) and decisions (diamonds)** from the user's point of view. It contains no technology. Frontend developers build routes from it, and testers write end-to-end tests from it.

```mermaid
flowchart TD
  start([Open Dozly]) --> login[Login page]
  login --> first{First visit?}
  first -- "yes (Should: diagnostics)" --> diag[Diagnostic quiz]
  diag --> profile[Skill profile + recommended path]
  profile --> map
  first -- no --> map[Course map<br/>modules M1–M8, locked / mandatory]

  map --> locked{Module unlocked?}
  locked -- no --> prereq[See which prerequisite is missing] --> map
  locked -- yes --> lesson[Lesson page]
  lesson --> task[Task page: description + visible tests]
  task --> ws[Workspace: editor, file tree, autosave]

  ws --> action{What next?}
  action -- "Run tests" --> results[Test panel<br/>filtered by feedback policy]
  results --> ws
  action -- "Ask for hint" --> hintleft{Hints left?}
  hintleft -- yes --> hint[Socratic hint shown] --> ws
  hintleft -- no --> nohint["“0 of 3 hints left”"] --> ws
  action -- "Submit" --> attempts{Attempts left?}
  attempts -- no --> blocked[Submission blocked:<br/>retry policy / contact advisor] --> ws
  attempts -- yes --> confirm[Confirm submit dialog]
  confirm --> pending[Submission status: “Being assessed”]

  pending --> wait{Feedback released?}
  wait -- "not yet (advisor reviewing)" --> pending
  wait -- yes --> feedback[Feedback page: scores, findings, recommendations]
  feedback --> passed{Passed?}
  passed -- "no: revise and resubmit" --> ws
  passed -- yes --> next{More modules?}
  next -- yes --> map
  next -- no --> final[Final project: upload ZIP or pull request]
  final --> fpending[Being assessed + advisor review]
  fpending --> fpassed{Final feedback released:<br/>passed?}
  fpassed -- "no: revise, attempts permitting" --> final
  fpassed -- yes --> cert["End-of-course feedback<br/>+ certificate (Could)"]
  cert --> done([End])
```

---

## 4. User flow: Advisor

```mermaid
flowchart TD
  start([Login as advisor]) --> home[Advisor home: courses + run inbox]

  home --> choice{What now?}
  choice -- "Author content" --> author[Task / rubric / feedback-policy editor]
  author --> publish[Publish new task version] --> home

  choice -- "Open run" --> run[Run page: header + Scorecard]
  run --> rstate{Run state?}
  rstate -- running --> watch[Timeline + dependency graph update live] --> rstate
  rstate -- failed --> rfailed[See which step failed + kept evidence]
  rfailed --> retry[Retry: starts a new run] --> run
  rstate -- "awaiting review" --> review[Review tab: draft report]

  run --> why[Click dimension card: “WHY?”]
  why --> findings[Findings & evidence] --> inspector[Agent inspector]
  run --> disagreements[Disagreements view]

  review --> pinned{Unresolved / needs-human-review items left?}
  pinned -- yes --> decide{Decide per item}
  decide -- "accept / reject / edit text" --> pinned
  decide -- "needs more proof" --> verify[Request verification]
  decide -- "agent failed / prompt fixed" --> rerun[Selective rerun]
  verify --> child[Child run starts,<br/>this run is superseded] --> run
  rerun --> child
  pinned -- no --> scores[Confirm AI-proposed scores]
  scores --> approve[Approve]
  approve --> release[Release to learner]
  release --> export[Optional: export report]
  export --> home

  choice -- "Follow a learner" --> journey[Learner journey: attempts, trends, hints]
  journey --> endfb[Write end-of-course feedback] --> home
```

---

## 5. Container diagram (C4 level 2)

Every box is a **separately running process** (one Docker container). This is the most important technical diagram. Read it left to right: the request path, then the data layer, then the async workers.

```mermaid
flowchart LR
  user(["Learner / Advisor<br/>browser"])
  web["<b>web</b><br/>React + nginx<br/>proxies /api → api"]
  api["<b>api</b><br/>FastAPI modular monolith<br/>auth · REST · SSE"]
  pg[("<b>postgres</b><br/>source of truth · outbox<br/>events · checkpoints")]
  blob[("<b>blob store</b><br/>file contents")]
  relay["<b>relay</b><br/>outbox → Kafka"]
  kafka[["<b>kafka</b><br/>run.commands · assist.requests<br/>sandbox.jobs · sandbox.results"]]
  orch["<b>orchestrator</b><br/>LangGraph · 12 agent roles<br/>LLM gateway"]
  sbx["<b>sandbox-worker</b><br/>Docker SDK"]
  runner[["runner containers<br/>no network · non-root"]]
  llm[("SAIA / LLM provider")]

  user -->|"1 · HTTP(S)"| web
  web -->|"2 · REST /api/*"| api
  api -.->|"SSE live events"| web
  api -->|"3 · SQL + outbox row"| pg
  api <-->|"files"| blob
  pg -->|"4 · outbox rows<br/>(relay polls)"| relay
  relay -->|"5 · produce"| kafka
  kafka -->|"6 · run.commands,<br/>assist.requests"| orch
  orch -->|"7 · findings, events,<br/>sandbox jobs (outbox)"| pg
  %% invisible link: keeps the blob store right of the orchestrator so labels don't overlap
  orch ~~~ blob
  blob -->|"snapshot files"| orch
  orch -->|"prompts (HTTPS)"| llm
  kafka -->|"sandbox.jobs"| sbx
  api -->|"job bundle<br/>(worker pulls, internal)"| sbx
  sbx -->|"tar via stdin"| runner
  sbx -->|"sandbox.results"| kafka
  kafka -->|"sandbox.results"| api
```

How to read it: numbers 1–7 are the start of a submission's path. The orchestrator's sandbox jobs take the same outbox → relay → kafka route, the worker pulls the files from the API's internal endpoint (directly on the Compose network, never through nginx), and the result comes back through Kafka to the **api**, which stores it. Not drawn, to keep the picture readable: Postgres `LISTEN/NOTIFY` wakes the `api` (new events) and the `orchestrator` (sandbox job finished). See diagram 8.

**The three channels (don't mix them up):** LangGraph state = between agents *inside* one run. Kafka = commands and jobs *between processes*. Postgres events + SSE = *showing* what happened to browsers.

---

## 6. Component diagram: modules inside the API (C4 level 3)

Arrows mean "calls the service of" and show the main dependencies. Every router also uses `identity` for authentication and authorization (not drawn). The full allow-list will live in the `import-linter` contract, and CI fails on any cross-module import that isn't in it.

```mermaid
flowchart LR
  subgraph api["api process"]
    direction LR
    identity["identity<br/><i>users, roles, sessions,<br/>memberships</i>"]
    courses["courses<br/><i>tasks, rubrics, policies,<br/>learning content</i>"]
    diagnostics["diagnostics<br/><i>quiz, skill profile</i>"]
    workspace["workspace<br/><i>drafts, snapshots, blobs,<br/>test runs, hints</i>"]
    submissions["submissions<br/><i>submit, limits,<br/>run request</i>"]
    assessment["assessment (read side)<br/><i>runs, findings, events,<br/>SSE, metrics</i>"]
    review["review<br/><i>decisions, overrides,<br/>release, export</i>"]
    progress["progress<br/><i>gating, journey,<br/>certificates</i>"]
    evaluation["evaluation<br/><i>datasets, experiments<br/>(eval schema)</i>"]
  end

  core[["packages/dozly-core<br/>contracts incl. sandbox job/result,<br/>state machines, assessment ORM,<br/>MessageBus + BlobStore ports"]]

  diagnostics --> courses
  workspace --> courses
  submissions --> workspace
  submissions --> courses
  submissions -->|"creates run (queued)"| assessment
  review --> assessment
  progress --> courses
  progress --> submissions
  progress --> review
  evaluation --> assessment

  workspace --> core
  submissions --> core
  assessment --> core
  review --> core
```

Inside every module: `router → service → repository → models`. A service may call **another module's service**, never its repository or tables.

---

## 7. Sequence: learner runs tests

Sequence diagrams show **order over time** for one use case. Read top to bottom. Solid arrows are calls, dashed arrows are replies.

```mermaid
sequenceDiagram
  autonumber
  actor L as Learner
  participant W as web
  participant API as api
  participant PG as postgres
  participant R as relay
  participant K as kafka
  participant S as sandbox-worker

  L->>W: types code
  W->>API: PUT /api/v1/workspaces/{id}/draft (debounced 2 s, If-Match: rev 41)
  API->>PG: UPDATE draft … WHERE rev = 41
  API-->>W: 200 rev 42 ("Saved")
  L->>W: clicks "Run tests"
  W->>API: POST /api/v1/workspaces/{id}/test-runs
  API->>PG: BEGIN · rate-limit check · snapshot · sandbox_job ·<br/>test_run(queued) · outbox(sandbox.jobs) · COMMIT
  API-->>W: 202 {test_run_id}
  R->>PG: poll outbox
  R->>K: produce sandbox.jobs
  K->>S: job (snapshot_id, visible test bundle, limits)
  S->>API: GET /internal/sandbox/jobs/{job_id} (already finished?)
  S->>API: GET /internal/sandbox/jobs/{job_id}/bundle (job token)
  API-->>S: tar stream (snapshot files + visible tests)
  S->>S: run container: tar → stdin, result JSON ← stdout
  S->>K: sandbox.results
  K->>API: consume result
  API->>PG: UPDATE sandbox_job + test_run · activity_event · NOTIFY
  API-->>W: SSE test_run.completed on /api/v1/me/events (filtered by policy)
  W-->>L: green / red test list
```

---

## 8. Sequence: submission → multi-agent assessment

This is **the** core flow. If you can draw it from memory, you understand the system.

```mermaid
sequenceDiagram
  autonumber
  actor L as Learner
  participant API as api
  participant PG as postgres
  participant K as kafka (via relay)
  participant O as orchestrator
  participant S as sandbox-worker
  participant LLM as LLM provider
  actor A as Advisor

  L->>API: POST /api/v1/tasks/{id}/submissions (Idempotency-Key)
  API->>PG: BEGIN · lock + increment attempt counter · snapshot · submission ·<br/>assessment_run(queued) · outbox(run.requested) · COMMIT
  API-->>L: 202 Accepted
  K->>O: run.requested(run_id)
  O->>PG: claim run (queued → running, lease), then commit Kafka offset
  Note over O,A: From here on, every step writes agent_execution rows + events.<br/>Postgres NOTIFY → api → SSE keeps the advisor's dashboard live.
  O->>PG: sandbox_job + outbox(sandbox.jobs)
  K->>S: sandbox.jobs (full suite + analyzers)
  S->>API: fetch job bundle (internal endpoint, job token)
  S->>K: sandbox.results
  K->>API: consume result
  API->>PG: store result in sandbox_jobs · NOTIFY sandbox_job_done
  PG-->>O: job done → orchestrator stores observations
  O->>LLM: Planner → plan (DAG of applicable agents)
  par specialists (waves from the DAG)
    O->>LLM: Correctness
  and
    O->>LLM: Security
  and
    O->>LLM: … other applicable specialists
  end
  opt handoff: "prove it with a test" (max 2 rounds)
    O->>PG: verification sandbox job (same path as above)
  end
  par independent reviewers
    O->>LLM: Evidence Reviewer
  and
    O->>LLM: Consistency Reviewer
  end
  opt challenges need proof (max 2 rounds)
    O->>PG: verification job, then re-review
  end
  O->>PG: consolidate → draft report · run → awaiting_review
  A->>API: POST /api/v1/reports/{id}/decisions (approve)
  API->>PG: advisor_decision · run → approved
  A->>API: POST /api/v1/reports/{id}/release
  API->>PG: run → released · report.released event · NOTIFY
  API-->>L: SSE "feedback released" on /api/v1/me/events
```

---

## 9. Sequence: advisor watches live, with reconnect

```mermaid
sequenceDiagram
  autonumber
  actor A as Advisor
  participant W as web (runReducer)
  participant API as api (LISTEN hub)
  participant PG as postgres

  A->>W: open run 142
  W->>API: GET /api/v1/runs/142
  API->>PG: read current state from tables
  API-->>W: run state incl. last_event_seq = 57
  W->>API: EventSource: GET /api/v1/runs/142/events?after=57
  API->>API: subscribe to hub first, then replay (skip seq already sent)
  API->>PG: SELECT events WHERE run_id = 142 AND seq > 57
  API-->>W: id 58, 59 …
  loop live
    PG-->>API: NOTIFY run_events (run_id, seq)
    API->>PG: read event row
    API-->>W: id: 60 · agent.completed
    W->>W: apply event to cache
  end
  Note over W,API: network drops
  W->>API: auto-reconnect: same URL + header Last-Event-ID: 60 (header wins over ?after)
  API-->>W: replay 61, 62 … then live again
  alt gap in seq detected
    W->>API: GET /api/v1/runs/142 (full refetch)
  end
```

Why `?after=` on the first connection: the browser's `EventSource` can't set headers. It sends `Last-Event-ID` only on its own automatic reconnects.

---

## 10. Activity diagram: agent workflow (LangGraph)

Activity diagrams show **steps, branches, parallel work and loops** inside one process. This one follows the LangGraph graph in design §9.3.

```mermaid
flowchart TD
  start([run.requested]) --> ingest[ingest: load task, snapshot, policy, config]
  ingest --> tools[tool_run: sandbox full suite + analyzers]
  tools --> planner[Planner: choose agents + dependency DAG]
  planner --> valid{plan valid?}
  valid -- no --> fallback[use task's default plan] --> schedule
  valid -- yes --> schedule[schedule: which nodes are ready?]

  schedule -- "Send() per ready node" --> spec[specialist node<br/>runs one agent definition]
  spec --> schedule
  schedule -- "nothing pending" --> collect[collect + dedupe findings]

  collect --> h{"handoff requests and<br/>fewer than 2 rounds?"}
  h -- yes --> verify[targeted verification<br/>Test Analysis writes test → sandbox] --> collect
  h -- no --> rev[[Evidence Reviewer ‖ Consistency Reviewer]]

  rev --> c{"challenges needing proof and<br/>fewer than 2 rounds?"}
  c -- yes --> reverify[verify → re-review] --> c
  c -- no --> consolidate[consolidate:<br/>resolve statuses · rubric scores · draft feedback]
  consolidate --> done([awaiting_review])

  budget{{budget exhausted?}} -.->|"anywhere: skip optional work,<br/>open items → unresolved"| consolidate
```

---

## 11. State machine diagrams

State machines are where bugs hide. Every status column in the database gets one, and the code enforces exactly these transitions (an illegal move raises).

### 11.1 Assessment run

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

- **Who moves the status:** the orchestrator does `queued → running → awaiting_review` or `failed`. The API does the advisor moves (`approved`, `superseded`, `released`). Each move is a conditional update (`… WHERE status = :expected`), so the two processes can't overwrite each other.
- A **retry** and a **child run** are new rows; the old run keeps its results. A retry doesn't use up a learner attempt.
- An orchestrator crash doesn't change the status: another instance re-claims the lease and resumes (`run.resumed`).

### 11.2 Agent execution

```mermaid
stateDiagram-v2
  [*] --> pending
  [*] --> reused: selective rerun copies parent output
  pending --> waiting: dependencies not finished
  waiting --> running: all dependencies finished
  pending --> running: no open dependencies
  pending --> skipped: not applicable / budget exhausted
  waiting --> skipped: budget exhausted
  running --> retrying: LLM 429 / 5xx / timeout
  retrying --> running: backoff elapsed (max 3 tries)
  running --> completed
  running --> failed: tries used up / invalid output / interrupted
  running --> cancelled: run stopped
  completed --> [*]
  failed --> [*]
  skipped --> [*]
  cancelled --> [*]
  reused --> [*]
```

- A dependency counts as **finished in any end state**. If it failed, the waiting agent still runs without those findings and says so in its rationale, so one failed agent never blocks the run.
- If the run stops, every open execution ends as `cancelled`.
- Re-running an agent (crash recovery, selective rerun) creates a **new row** with `attempt + 1`. End states never change again.

### 11.3 Finding

```mermaid
stateDiagram-v2
  [*] --> proposed: specialist creates
  proposed --> under_review: reviewers start
  under_review --> confirmed: tool evidence confirms
  under_review --> accepted: both reviewers agree, not tool-verifiable
  under_review --> rejected: verification refutes
  under_review --> unresolved: disagreement / escalation / bounds hit
  confirmed --> [*]
  accepted --> [*]
  rejected --> [*]
  unresolved --> [*]
  note right of under_review
    needs_human_review is a separate flag:
    any escalate, or severity ≥ high and not confirmed.
    Advisor edits go to review.finding_overrides,
    never into these states.
  end note
```

---

## 12. Class diagram: the agent contract

Class diagrams show **structure**: types, fields and relationships. Draw them only for the parts where the shape matters across teams. For Dozly, that's the agent contract in `packages/dozly-core` (design §9.2, §9.4, §9.6, §9.7).

```mermaid
classDiagram
  direction LR

  class AgentInput {
    +str run_id
    +AgentRole agent
    +TaskContext task
    +list~FileRef~ files
    +list~Observation~ observations
    +list~FindingRef~ upstream_findings
    +list~str~ focus
  }

  class AgentOutput {
    +list~FindingDraft~ findings
    +list~HandoffRequest~ handoff_requests
    +str summary
    +str rationale
    +list~str~ examined
    +list~str~ not_applicable_criteria
  }

  class FindingDraft {
    +str criterion_id
    +Dimension dimension
    +str title
    +str description
    +Kind kind
    +Severity severity
    +list~CodeLocation~ locations
    +list~str~ evidence_refs
    +str rationale
    +str recommendation
    +float confidence
  }

  class CodeLocation {
    +str file
    +int start_line
    +int end_line
  }

  class Observation {
    +str id
    +str source_tool
    +str tool_version
    +str kind
    +dict data
  }

  class FindingState {
    +str finding_id
    +FindingStatus status
    +bool needs_human_review
    +list~FindingDraft~ revisions
  }

  class HandoffRequest {
    +str handoff_id
    +AgentRole from_agent
    +AgentRole to_agent
    +str finding_id
    +str objective
    +list~str~ context_refs
  }

  class Challenge {
    +str finding_id
    +AgentRole reviewer_role
    +Verdict verdict
    +str rationale
    +list~str~ evidence_refs
    +str next_action
  }

  class Kind {
    <<enumeration>>
    confirmed
    suspected
    missing_evidence
    not_applicable
  }

  class FindingStatus {
    <<enumeration>>
    proposed
    under_review
    confirmed
    accepted
    rejected
    unresolved
  }

  class Verdict {
    <<enumeration>>
    agree
    disagree
    needs_verification
    unresolved
    escalate
  }

  AgentInput "1" o-- "0..*" Observation : observations
  AgentOutput "1" *-- "0..*" FindingDraft : findings
  AgentOutput "1" *-- "0..*" HandoffRequest : handoff_requests
  FindingDraft "1" *-- "0..*" CodeLocation : locations
  FindingDraft ..> Observation : evidence_refs
  FindingDraft ..> Kind
  FindingState "1" o-- "1..*" FindingDraft : revisions
  FindingState ..> FindingStatus
  HandoffRequest ..> FindingState : finding_id
  Challenge ..> FindingState : finding_id
  Challenge ..> Verdict
```

**How to read the arrows:** `*--` composition (the part lives inside the whole), `o--` aggregation (the whole holds parts that also exist on their own), `..>` dependency (refers to by id or type).

Two things that are easy to mix up: `Kind` is what the **agent** claims about its own evidence, and `FindingStatus` is what the **review process** decided. `FindingState` is the in-run form of one finding (one row in `findings` plus its `finding_revisions`).

---

## 13. Entity-relationship diagram (core)

Crow's foot notation: `||` exactly one, `|o` / `o|` zero or one, `|{` one or more, `o{` zero or more. The symbol next to an entity says how many of **that** entity take part.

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

  ASSESSMENT_RUN {
    uuid id PK
    uuid submission_id FK
    uuid parent_run_id FK "null for a first run"
    text status
    text review_scope "codebase or pull_request"
    uuid base_snapshot_id FK "pull_request only"
    uuid head_snapshot_id FK
    jsonb plan
    text config_hash
    bigint last_event_seq
    text lease_owner
    timestamptz lease_expires_at
  }
  ASSESSMENT_EVENT {
    uuid run_id PK, FK
    bigint seq PK
    uuid event_id UK
    text type
    text agent
    jsonb payload
    jsonb refs
  }
  FINDING {
    uuid id PK
    uuid run_id FK
    uuid created_by_execution FK
    text dimension
    text criterion_id
    text current_status
    bool needs_human_review
  }
  SANDBOX_JOB {
    uuid job_id PK "deterministic for run-scoped jobs"
    text purpose
    uuid snapshot_id FK
    uuid run_id FK "null for learner test runs"
    text status
    jsonb result
  }
```

Why some lines look the way they do: a sandbox job belongs to **zero or one** run (learner test runs have none). A run has **zero or one** parent (first runs have none). An LLM call belongs to **zero or one** agent execution (hint calls belong to a hint request instead). Every finding has **at least one** revision, because the first version is a revision too.

---

## 14. Deployment diagram (local / university server)

Shows **where things run**: hosts, containers, ports, volumes and networks. `:8000 → host :8000` means the container port is published on the host, so you can reach it directly for debugging (API docs at `localhost:8000/docs`, `psql` on `5432`, Kafka tools on `localhost:9092`). Today `docker-compose.yml` defines `postgres`, `api` and `web`, plus `kafka` behind the optional `kafka` profile (`docker compose --profile kafka up -d`). The `relay` and `sandbox-worker` arrive in slice S2 and the `orchestrator` in S3.

```mermaid
flowchart TB
  dev(["Developer / user browser"])

  subgraph host["Docker host (laptop or university VM)"]
    direction TB
    subgraph net["compose default network"]
      web["web · nginx<br/>:80 → host :5173"]
      api["api · uvicorn<br/>:8000 → host :8000"]
      pg[("postgres:16-alpine<br/>:5432 → host :5432")]
      kafka[["kafka · apache/kafka 3.8.1<br/>profile 'kafka' (optional today)<br/>INTERNAL kafka:19092<br/>EXTERNAL localhost:9092"]]
      relay["relay <i>(planned, S2)</i>"]
      orch["orchestrator <i>(planned, S3)</i>"]
      sbx["sandbox-worker <i>(planned, S2)</i>"]
    end
    dock[["Docker daemon<br/>/var/run/docker.sock"]]
    runners[["runner containers<br/>--network none, no mounts"]]
    vol[("named volumes<br/>denkbyte_pg_data · denkbyte_kafka_data<br/>+ blobs (planned)")]
  end

  dev -- ":5173" --> web
  web -- "/api/ → api:8000<br/>(/api/internal/ → 404)" --> api
  api --> pg
  api -.->|"planned: kafka:19092"| kafka
  relay --> pg
  relay --> kafka
  orch --> pg
  orch --> kafka
  sbx --> kafka
  sbx -- "internal endpoints<br/>api:8000 + job token" --> api
  sbx -- "socket (only this container)" --> dock
  dock --> runners
  pg --- vol
  kafka --- vol
```

Security points to show on this diagram:
- **Only `sandbox-worker` gets the Docker socket**, which is root-equivalent on the host, so the worker holds no DB password and no LLM keys. Runner containers have no network and no mounts.
- The worker calls the API's internal endpoints directly on the Compose network; nginx answers `/api/internal/` with 404. In development port 8000 is also published to the host, so the **job token** is the real protection. Don't publish 8000 on the demo server.
- The API doesn't connect to Kafka yet (no Kafka settings in its compose service). It needs `kafka:19092` once it consumes `sandbox.results`.

---

## 15. Ownership map (who builds what)

```mermaid
flowchart LR
  P8["8 · Learner + Advisor UI"]
  P2["2 · Identity & Courses<br/>+ learning content"]
  P3["3 · Workspace & Submissions"]
  P7["7 · Assessment API & Realtime"]
  P6["6 · Agent System"]
  P4["4 · Sandbox Runner"]
  P9["9 · Evaluation"]
  X["Platform & DevOps (1)<br/>+ Messaging (5)<br/><i>compose, CI, migrations,<br/>outbox, Kafka: used by every part</i>"]

  P8 -->|"OpenAPI"| P2
  P8 -->|"OpenAPI"| P3
  P8 -->|"OpenAPI + events"| P7
  P3 -->|"run.requested"| P6
  P6 -->|"findings, events"| P7
  P6 -->|"job contract"| P4
  P3 -->|"job contract"| P4
  P9 -->|"run.requested<br/>(evaluation modes)"| P6
  P9 -->|"reads runs + findings"| P7
  %% invisible link: parks the cross-cutting box at the far right, away from the arrows
  P7 ~~~ X
```

Every arrow is a **contract**. Agree on it first, then each part can be built against a fake of the other side.

---

## 16. Diagrams worth adding later

| Diagram | When |
| --- | --- |
| Screen wireframes (Figma / Excalidraw) for the 10 advisor views | before the advisor dashboard slice S4 |
| Threat model / data-flow diagram with trust boundaries | with the sandbox slice S2 |
| Sequence: selective rerun (design §6.5) and PR review mode (design §6.7) | when those slices start (S6, S7) |
| Evaluation pipeline (dataset → configurations → metrics) | at the evaluation slice S8 |

**Tools:** Mermaid in the repo for everything that must stay in sync with code. Use Excalidraw or a whiteboard for brainstorming, then redraw the result in Mermaid. Use draw.io or PlantUML only if a diagram really needs a layout Mermaid can't do.

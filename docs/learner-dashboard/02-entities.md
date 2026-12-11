# Learner Dashboard: Entities (Stage 2 of 5)

| | |
| --- | --- |
| Status | v0.2. Decisions in §10 agreed on 2026-12-07 |
| Input | [`01-requirements.md`](01-requirements.md) (business rules BR-1…BR-15) |
| Scope | **v1 in detail.** Entities of later releases are listed in §9, to be detailed when we build them. |
| Next stage | `03-apis.md` |

---

## 1. Theory in short

- **Entity:** something with an identity that stays the same while its data changes. A learner changes their name but is still the same learner.
- **Value object:** just a value, with no identity of its own. An attempt policy or a list of objectives is an example. Value objects live inside an entity, often as a JSON column.
- **Invariant:** a rule that must always be true. For each one, decide **where** it's enforced:
  1. a database constraint (strongest: nothing can break it);
  2. service code (one place in the application);
  3. the content loader (checked once, when course files are imported).
- **Ownership:** every table has exactly one module that writes it (ADR-001). Other modules read it through that module's service.
- **Store facts, derive views:** store what happened ("task passed"). Compute what follows from it ("module completed") instead of storing it twice.

---

## 2. Two kinds of data

| Kind | Examples | How it changes | Written by |
| --- | --- | --- | --- |
| **Course content** | modules, lessons, tasks | rarely, and only through the seed loader. Every change creates a new version. | `courses` |
| **Learner state** | account, enrolment, task progress | constantly, per learner | `identity`, `progress` |

They're kept apart because they behave differently:
- Course content is the same for all learners and is read-only for them.
- Learner state is personal data (GDPR), and every query on it must be limited to the logged-in learner.

---

## 3. Entities (v1)

IDs are UUIDv7, generated in the application (SDD §11.2). Each module has its own Postgres schema (`courses.*`, `identity.*`, `progress.*`).

### 3.1 Course content (`courses` module)

| Entity | Key attributes | Notes |
| --- | --- | --- |
| **Course** | id, key, title, description | `key` is the stable name from the content files, e.g. `python-secure-web` |
| **EnrolmentCode** | code, course_id, active, expires_at | The code learners type when registering (BR-15) |
| **Module** | id, course_id, key, position, title, topic, purpose, objectives, mandatory | `objectives` is a list (value object) |
| **ModulePrerequisite** | module_id, requires_module_id | "M2 requires M1" (BR-1) |
| **Lesson** | id, module_id, key, position, title | Identity of a lesson |
| **LessonVersion** | lesson_id, version, body_md, content_hash, published_at | Immutable. Lesson text and examples (LEARN-01, COURSE-07) |
| **Task** | id, module_id, key, position, type | `type` = practice / graded / milestone / final |
| **TaskVersion** | task_id, version, content, content_hash, published_at | Immutable. `content` holds the value objects below |
| **TaskFile** | task_version_id, kind, path, content, sha256 | `kind` = starter / visible_test / hidden_test / solution |

Value objects inside `TaskVersion.content` (from PRD §3.2):
- description, learning objectives, prerequisites (display only, BR-14), expected behaviour
- **AssistancePolicy:** which hints, tests and feedback are allowed (LEARN-05)
- **AttemptPolicy:** limit, window (per day / in total), retry policy (BR-7, BR-8)
- assessment dimensions and a rubric reference (COURSE-10)

**The current version is the one learners see.** It's the highest `version` of a task or lesson. There's no draft state, because there's no authoring UI (COURSE-02): every imported version is published.

### 3.2 Identity (`identity` module)

| Entity | Key attributes | Notes |
| --- | --- | --- |
| **User** | id, email, display_name, password_hash, role, active, created_at | `role` = learner / advisor / admin. `active = false` blocks login (AUTH-04) |
| **Session** | id, user_id, token_hash, created_at, expires_at, revoked_at | Server-side session behind the cookie (SDD §13.1) |
| **CourseMembership** | user_id, course_id, course_role, joined_at, enrolment_code | Created at registration from the course code (BR-15) |

### 3.3 Progress (`progress` module)

| Entity | Key attributes | Notes |
| --- | --- | --- |
| **TaskProgress** | user_id, task_id, status, started_on_version, started_at, passed_at, passed_submission_id | `status` = started / passed. Created when the learner first opens a task in the workspace. `passed_submission_id` stays empty until v2. |

**There's no table for module or course progress.** Both are computed from `TaskProgress` (§5).

---

## 4. ER diagram (v1)

```mermaid
erDiagram
  COURSE ||--o{ MODULE : contains
  COURSE ||--o{ ENROLMENT_CODE : "joined with"
  MODULE ||--o{ MODULE_PREREQUISITE : "requires (module_id)"
  MODULE ||--o{ MODULE_PREREQUISITE : "is required by (requires_module_id)"
  MODULE ||--o{ LESSON : contains
  LESSON ||--|{ LESSON_VERSION : "versioned as"
  MODULE ||--o{ TASK : contains
  TASK ||--|{ TASK_VERSION : "versioned as"
  TASK_VERSION ||--o{ TASK_FILE : has
  USER ||--o{ SESSION : has
  USER ||--o{ COURSE_MEMBERSHIP : has
  COURSE ||--o{ COURSE_MEMBERSHIP : has
  USER ||--o{ TASK_PROGRESS : has
  TASK ||--o{ TASK_PROGRESS : "tracked by"
  TASK_VERSION ||--o{ TASK_PROGRESS : "started on"

  MODULE {
    uuid id PK
    uuid course_id FK
    text key
    int position
    text title
    bool mandatory
  }
  TASK {
    uuid id PK
    uuid module_id FK
    int position
    text type "practice | graded | milestone | final"
  }
  TASK_VERSION {
    uuid task_id PK, FK
    int version PK
    jsonb content
    text content_hash
  }
  TASK_FILE {
    uuid task_version_id FK
    text kind "starter | visible_test | hidden_test | solution"
    text path
    text content
  }
  TASK_PROGRESS {
    uuid user_id PK, FK
    uuid task_id PK, FK
    text status "started | passed"
    uuid passed_submission_id "v2"
  }
  USER {
    uuid id PK
    text email UK
    text role
    bool active
  }
```

Foreign keys across module schemas (for example `progress.task_progress.task_id → courses.tasks.id`) are allowed, because they protect integrity. Code in one module still reads another module's data only through that module's service.

---

## 5. Derived data: module status

One pure function in the `progress` module computes every module's status from the course structure and the learner's `TaskProgress`:

```
required tasks(m) = tasks of m with type graded, milestone or final       (BR-12)
completed(m)      = every required task of m has status "passed"
locked(m)         = some prerequisite of m is not completed               (BR-1)

status(m) = locked       if locked(m)
          = completed    if completed(m)
          = in_progress  if the learner has any TaskProgress in m
          = available    otherwise
```

**Why compute instead of store:** the estimate in Stage 1 says a learner has at most about 30 tasks, so computing this on every request takes microseconds. A stored status would have to be updated on every change, and it could drift out of sync with the facts.

**A known edge case:** if the content team adds a new required task to a module that a learner already completed, the module becomes "in progress" again for that learner. Rule for the content team: don't add required tasks to a module during a running course.

---

## 6. Invariants

| ID | Invariant | From | Enforced by |
| --- | --- | --- | --- |
| INV-1 | Published task versions, lesson versions and task files never change. | BR-3, LD-N13 | **DB:** a trigger rejects UPDATE and DELETE. `UNIQUE(task_id, version)`, `UNIQUE(lesson_id, version)` |
| INV-2 | Hidden tests and solutions never reach a learner. | BR-4, LD-N3 | **Service:** the learner-facing repository selects only `starter` and `visible_test` files. A test scans every learner response. |
| INV-3 | Prerequisites form a graph with no cycles, inside one course, with no module requiring itself. | BR-1 | **DB:** `CHECK (module_id <> requires_module_id)`. **Loader:** rejects cycles and links across courses. |
| INV-4 | Every module has at least one required task (graded, milestone or final). | BR-12 | **Loader.** Without it, a module with no required tasks would count as completed. |
| INV-5 | Module status is computed by one function and never stored. | BR-1, BR-12 | **Service:** one pure function, unit-tested with a table of cases |
| INV-6 | A passed task stays passed: status only moves started → passed. | BR-12 | **Service:** conditional update `… WHERE status = 'started'` |
| INV-7 | One progress row per learner per task. | — | **DB:** `UNIQUE(user_id, task_id)` |
| INV-8 | One membership per user per course. | AUTH-05 | **DB:** `UNIQUE(user_id, course_id)` |
| INV-9 | A learner reads only courses they belong to, and only their own progress. | BR-6, LD-N2 | **Service:** every repository method for learner data takes the logged-in principal and filters on it |
| INV-10 | Lessons and tasks of a locked module are not served. | BR-13 | **Service:** checks the module status before returning them |
| INV-11 | Registration needs an active, unexpired code, and creates the user and the membership in one transaction. | BR-15 | **Service:** one DB transaction in `identity` |
| INV-12 | Emails are unique, ignoring upper/lower case. | — | **DB:** unique index on `lower(email)` |
| INV-13 | Positions are unique within their parent (modules in a course, lessons and tasks in a module). | — | **DB:** `UNIQUE(course_id, position)` and similar |

---

## 7. Ownership

| Module | Writes these tables | Reads from other modules (through their service) |
| --- | --- | --- |
| `courses` | courses, enrolment_codes, modules, module_prerequisites, lessons, lesson_versions, tasks, task_versions, task_files | — |
| `identity` | users, sessions, course_memberships | `courses`: check an enrolment code |
| `progress` | task_progress | `courses`: module and task structure. `identity`: membership |

---

## 8. Content storage

```
content/ folder in git           loader                         Postgres            API → dashboard
(Markdown + YAML files)    →     validates, creates versions →  runtime store   →   reads from here
 authors write here               runs on deploy and in CI
```

- **Authors write files, and the API reads Postgres.** Files give history and review through merge requests. Postgres enforces the invariants and joins content with learner progress.
- **The loader reads through a `ContentSource` interface** (SDD principle P5). Today that's `FileContentSource`. A CMS can be added later as another adapter without changing anything after the loader.
- **Images** live in `content/…/assets/` and are served as static files, never stored in the database. **Videos** are linked from the university's video platform.
- **CI runs the loader's validation** on every merge request, so broken content (cycles, missing required tasks, broken links) never reaches the database.
- **No headless CMS for now.** It would add another system to run, a second source of truth, and a second place where hidden tests could leak. COURSE-02 (editing UI) is a grey row.

---

## 9. Later releases (listed, detailed when built)

| Release | Entity | Owner | What it is |
| --- | --- | --- | --- |
| v2 | Draft *(read only)* | `workspace` | The learner's saved code, so **Continue** can reopen it (LEARN-12/14) |
| v2 | Submission, AttemptCounter *(read only)* | `submissions` | Submission history and attempts left (LEARN-07/08/10) |
| v2 | AssessmentReport, FeedbackItem *(read only)* | `review` | Released feedback (LEARN-07, REVIEW-07/08). A released passing assessment sets `TaskProgress.status = passed`. |
| v2 | RemedialRequirement | `progress` | "Revisit M6 before another final-project attempt" (BR-8, LEARN-11) |
| v2 | "New feedback" marker | `progress` | Whether the learner has seen a released report yet (LD-F16) |
| v3 | Skill | `courses` | Skill tags on tasks and diagnostic questions (PRD §3.2) |
| v3 | Course.diagnostic_mode | `courses` | Diagnostic is mandatory or optional (SKILL-02) |
| v3 | DiagnosticQuestion, DiagnosticAttempt | `diagnostics` | Questions with skill and difficulty, and the learner's answers (SKILL-01/03) |
| v3 | SkillProfile, Recommendation | `diagnostics` | Provisional skill levels and suggested start or practice (SKILL-04…07) |
| v4 | Certificate | `progress` | Issued automatically when BR-10 is met (FINAL-09/10) |

---

## 10. Decisions (agreed 2026-12-07)

| # | Decision | Options considered | Agreed | Why |
| --- | --- | --- | --- | --- |
| 1 | Module status: store it or compute it? | store in a `module_progress` table · compute on read | **Compute** (§5) | Cheap at our size, and it can't drift out of sync with the facts. |
| 2 | Version lessons like tasks? | lessons edited in place · Lesson + LessonVersion | **Version them** | COURSE-07 says course materials are versioned, and the loader logic is the same as for tasks. |
| 3 | Where do task file contents live? | inline in `task_files` · shared blob store | **Inline** | The files are small text. A shared blob table would make `courses` depend on `workspace`. *Differs from SDD §11.2 (`task_tests.blob_sha`); update the SDD.* |
| 4 | How is content stored and edited? | files → loader → Postgres · JSON in the frontend · own editing UI · headless CMS | **Files in git → loader → Postgres**, behind a `ContentSource` interface (§8) | Fits the invariants, adds no new system, and leaves a CMS possible later. |

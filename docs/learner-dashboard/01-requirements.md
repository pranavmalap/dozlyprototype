# Learner Dashboard: Requirements (Stage 1 of 5)

| | |
| --- | --- |
| Status | v0.3. All decisions in §10 agreed on 2026-12-07 |
| Sources | Dozly PRD v0.2, official course description (via [`requirements-coverage.md`](../architecture/requirements-coverage.md)), [`system-design.md`](../architecture/system-design.md) (SDD) |
| C4 level | Level 1: System Context (§1.3) |
| Next stage | `02-entities.md` |

> **How this fits the design process.** 1 Requirements → 2 Entities → 3 APIs → 4 Design (C4 Level 2) → 5 In-depth design (C4 Level 3). Every row here has an ID and a source, so later stages can say which requirement they satisfy. `LD-` IDs are specific to this product and trace back to PRD IDs. §11 checks that every learner-related PRD item landed somewhere.

---

## 1. Scope

### 1.1 Scope statement

> The Learner Dashboard is the learner's home in Dozly. It shows the course and its learning material, what to do next, how far the learner has come, the status of their submissions, their released feedback and, later, their skill profile and certificate. It starts after login and ends where the workspace editor begins.

### 1.2 What the course map shows (PRD §3.1)

Course: **Python Programming and Secure Web Application Development**. Final project: **Online-Shop Backend**.

| Module | Learning topic | Practical task |
| --- | --- | --- |
| M1 | Functions and arithmetic | Price Calculator |
| M2 | Conditions and validation | Product Validator |
| M3 | Lists, dictionaries, and loops | Shopping Cart |
| M4 | OOP and modular design | Product and Order Models |
| M5 | Testing and refactoring | Shopping Cart Tests |
| M6 | Secure programming | Secure Product Search |
| M7 | REST API and database | Product and Order API |
| M8 | Authentication and documentation | Protected API |
| Final | Integrated application development | Online-Shop Backend |

### 1.3 System context (C4 Level 1)

The Learner Dashboard is one part of Dozly. For this design we draw the boundary around it and treat the other parts of Dozly as neighbours.

```mermaid
flowchart LR
  L["Learner<br/>[person]"] -->|"reads material, takes diagnostic,<br/>tracks progress and feedback"| LD["Learner Dashboard<br/>[system in scope]"]
  A["Advisor<br/>[person]"] -.->|"indirect: configures mandatory modules,<br/>limits, diagnostic; releases feedback"| LD
  CT["Content team<br/>[person]"] -->|"course files<br/>(YAML + Markdown, seeded)"| LD
  AD["Administrator<br/>[person]"] -->|"activates / deactivates accounts"| ID
  LD -->|"who is logged in, which role?"| ID["Identity<br/>[Dozly part]"]
  LD -->|"open task, resume draft"| WS["Workspace<br/>[Dozly part]"]
  LD -->|"my submissions, attempts left,<br/>released feedback"| SR["Submissions & Review<br/>[Dozly part]"]
```

**No external systems.** The dashboard makes no LLM calls and sends no data outside Dozly.

---

## 2. Users

| User | Relationship to the dashboard |
| --- | --- |
| Learner | Primary user. Everything in §3. |
| Advisor | Indirect. Their configuration (mandatory modules, prerequisites, submission limits, diagnostic mandatory/optional, approval policy) and their release decisions change what the learner sees. |
| Administrator | Indirect. Activates and deactivates learner accounts (AUTH-04). |
| Content team | Writes the course files that are seeded into the dashboard (COURSE-02 authoring UI is out of scope). |

---

## 3. Functional requirements

Release plan: **v1** can be built now. **v2** needs the Workspace and Submissions & Review parts of Dozly (slices S1–S5). **v3** needs the diagnostics module (SDD slice S9). **v4** is a Could.

### A. Access

| ID | As a learner, I can… | Source | Prio | Release |
| --- | --- | --- | --- | --- |
| LD-F1 | register an individual account using the course code from my advisor, which also enrols me in that course | AUTH-01/05 | S | v1 |
| LD-F2 | log in and land on my dashboard with the learner role. A deactivated account can't log in. | AUTH-01/02/04 | S (M via AUTH-03) | v1 |

### B. Learning material

| ID | As a learner, I can… | Source | Prio | Release |
| --- | --- | --- | --- | --- |
| LD-F3 | see the course map: the course, modules M1–M8 and the Final project in order, each with its learning topic, practical task and purpose | COURSE-03, PRD §3.1, objective 1 | M | v1 |
| LD-F4 | see each module's status (*locked / available / in progress / completed*) and a *mandatory* badge | COURSE-06/09, LEARN-09 | S | v1 |
| LD-F5 | see why a module is locked (which prerequisite is missing) | COURSE-06, learner user flow | S | v1 |
| LD-F6 | open a module and see its objectives, lessons, and tasks with their type (practice / graded / milestone / final) | LEARN-01, COURSE-05 | M | v1 |
| LD-F7 | read lessons and their examples | LEARN-01 | M | v1 |
| LD-F8 | open a task page showing every learner-visible field: description, type, learning objectives, prerequisites, expected behaviour, visible tests, permitted assistance, attempt policy, and how it will be assessed (dimensions, rubric criteria and weights) | COURSE-01/04/10, LEARN-04/05/08, PRD §3.2 | M | v1 |
| LD-F9 | go from a task to the workspace to start or continue coding | LEARN-02 | M | v1 |

### C. Progress and next steps

| ID | As a learner, I can… | Source | Prio | Release |
| --- | --- | --- | --- | --- |
| LD-F10 | see my completed modules, pending tasks, overall progress, and completion of required modules and milestone tasks. *v1 shows the structure and pending tasks. "Passed" states arrive with v2.* | LEARN-09, FINAL-08 | S | v1 → v2 |
| LD-F11 | use **Continue** to reach my next pending task, or reopen my last unfinished activity with my saved draft. *Draft restore works once the Workspace exists.* | LEARN-12/14, UX-9 | S | v1 |

### D. Submissions and feedback

| ID | As a learner, I can… | Source | Prio | Release |
| --- | --- | --- | --- | --- |
| LD-F12 | see my submissions per task and their status: *being assessed / feedback released / assessment delayed* | LEARN-03/07, NFR-05, UX-11 | S | v2 |
| LD-F13 | see how many attempts I have left (by default 3 per day for graded tasks and 3 in total for the final project, as configured) | LEARN-08/10 | S | v2 |
| LD-F14 | when I reach a limit, see what happens next: when I can try again, or which modules or milestone tasks I must revisit first | LEARN-11, PRD §2.4 retry rules | S | v2 |
| LD-F15 | open released feedback: rubric scores, actionable findings and suggestions. Test results (observed) are shown separately from AI-written comments. | LEARN-07, REVIEW-07/08, EXEC-06, UX-8 | S | v2 |
| LD-F16 | be told on the dashboard when feedback has been released | LEARN-07, UX-11 | S | v2 |
| LD-F17 | reach the final project and submit a multi-file project once it's unlocked | FINAL-01, COURSE-03 | M | v2 |

### E. Diagnostic and personalisation

| ID | As a learner, I can… | Source | Prio | Release |
| --- | --- | --- | --- | --- |
| LD-F18 | take the initial diagnostic. I can skip it if it's optional; I must finish it before continuing if it's mandatory. | SKILL-01/02 | S | v3 |
| LD-F19 | see my provisional skill profile with results per skill | SKILL-03/04 | S | v3 |
| LD-F20 | get a recommended starting module or extra practice. Mandatory modules still apply. | SKILL-05, COURSE-09, PRD §2.3 business rule | S | v3 |
| LD-F21 | get practice tasks for my knowledge gaps, with my profile updated from approved assessments | SKILL-06/07, UX-9 | C | v3 |

### F. Completion

| ID | As a learner, I can… | Source | Prio | Release |
| --- | --- | --- | --- | --- |
| LD-F22 | receive a certificate automatically once the certification rule (BR-10) is met. It shows my details, the course, completion information and a unique certificate ID. | FINAL-09/10, PRD certification rule | C | v4 |

---

## 4. Acceptance criteria (key requirements)

Written as *Given / When / Then* so each one maps to a test.

**LD-F5: locked module**
- *Given* M2 requires M1, and I haven't completed M1
- *When* I open the course map
- *Then* M2 shows "Locked: complete M1 to unlock"
- *And* I can't open M2's tasks, even by typing the URL. The server enforces this, not only the UI.

**LD-F8: task page never leaks**
- *Given* the task "Price Calculator" has visible tests, hidden tests and a reference solution
- *When* I open the task
- *Then* I see the visible tests, the objectives, the expected behaviour and the permitted assistance
- *And* no API response contains the hidden tests or the reference solution.

**LD-F12: platform failure is not my fault**
- *Given* the assessment of my submission failed because of a platform error
- *When* I open the task
- *Then* I see "Assessment delayed. No action needed."
- *And* the failed run doesn't use up one of my attempts.

**LD-F13 / LD-F14: submission limits**
- *Given* a graded task allows 3 submissions per day, and I've submitted 3 times today
- *When* I open the task
- *Then* I see "0 of 3 submissions left today. Resets at midnight", and submitting is disabled with that reason shown.
- *Given* I've used all 3 final-project attempts, and the retry policy requires revisiting M6
- *Then* the dashboard shows "Revisit M6 before another attempt" with a link to M6.

**LD-F15: feedback only after release**
- *Given* my graded submission is waiting for advisor approval
- *When* I open the task
- *Then* I see "Being assessed", and no scores or findings, even through the API
- *When* the advisor releases it
- *Then* I see rubric scores and findings with suggestions. Test results are labelled as test output, and comments are labelled AI-generated.

**LD-F18: mandatory diagnostic**
- *Given* the advisor made the diagnostic mandatory and I haven't finished it
- *When* I log in
- *Then* I'm taken to the diagnostic, and the course map isn't available until I finish it.
- *Given* the diagnostic is optional
- *Then* I can skip it and go straight to the course map.

**LD-F20: mandatory modules win**
- *Given* my diagnostic suggests I could start at M4, and M1–M3 are mandatory
- *When* I open the dashboard
- *Then* M1–M3 stay required, and the recommendation can't unlock M4 early.

*(LD-F10 is left as an exercise.)*

---

## 5. Business rules

These become invariants (rules the data must always satisfy) in Stage 2.

| ID | Rule | Source |
| --- | --- | --- |
| BR-1 | A module is available only when all its prerequisite modules are completed. | COURSE-06 |
| BR-2 | Mandatory modules can't be skipped, whatever the diagnostic suggests. | COURSE-09, PRD §2.3 business rule |
| BR-3 | A learner sees the current published task version. A published version never changes. | COURSE-07 |
| BR-4 | Hidden tests and reference solutions never leave the server. | COURSE-01, PRD §3.2, SDD §11.2 |
| BR-5 | Feedback that needs approval is visible only after an advisor releases it. | REVIEW-07, NFR-12 |
| BR-6 | A learner sees only their own progress, submissions and feedback. | AUTH-03, NFR-01 |
| BR-7 | Default limits: graded tasks 3 counted submissions per day, final project 3 counted submissions in total. Advisors can change them. A run that fails because of the platform isn't counted. | LEARN-08/10, SDD §6.4 |
| BR-8 | After the final-project limit is reached, the retry policy may require revisiting specific modules or milestone tasks first. | LEARN-11, PRD §2.4 |
| BR-9 | A mandatory diagnostic must be finished before the learner continues. An optional one can be skipped. | SKILL-02 |
| BR-10 | Certificate eligibility: required modules completed, required milestone assessments passed, minimum final-project grade reached, approval requirements satisfied. The certificate is then issued automatically. | PRD certification rule, FINAL-09 |
| BR-11 | Which assessments need advisor approval depends on the configured assessment policy. | PRD §2.8, SDD D4 |
| BR-12 | A module is completed when all its required tasks (graded, milestone and final) are passed. Practice tasks are optional. "Passed" means a released assessment meets the rubric threshold. | §10 decision 1, FINAL-08 |
| BR-13 | A locked module shows only its title, topic, purpose and the missing prerequisite. Its lessons and tasks are not served. | §10 decision 2 |
| BR-14 | Task prerequisites are shown on the task page but not enforced. Only module prerequisites gate access. | §10 decision 3 |
| BR-15 | Registration needs a valid, active course code. It creates the account and the course membership together. | §10 decision 4, AUTH-01/05 |

---

## 6. Non-functional requirements

| ID | Quality | Requirement (measurable) | Source | How we check |
| --- | --- | --- | --- | --- |
| LD-N1 | Performance | Dashboard, module, lesson, task and feedback pages: p95 < 2 s under the workload in §9 | UX-6; target taken from NFR-04 | timed end-to-end test |
| LD-N2 | Security | Another learner's data returns **404** | NFR-01, AUTH-03 | one API test per endpoint |
| LD-N3 | Security | No response contains hidden tests or reference solutions | BR-4 | test that scans every response |
| LD-N4 | Security | Lesson content can't run scripts in the browser | NFR-01, UX-10 | test with a `<script>` tag inside a lesson |
| LD-N5 | Privacy | No learner data leaves Dozly. No personal data in logs. | NFR-03 | external data-flow table (SDD §13.4) unchanged, log review |
| LD-N6 | Accessibility | WCAG 2.2 AA: usable with the keyboard only, works with screen readers, readable contrast, status never shown by colour alone | NFR-08, UX-1 | axe scan plus a keyboard and screen-reader walkthrough |
| LD-N7 | Usability | From login to the current task in ≤ 2 clicks. From the dashboard to released feedback in ≤ 2 clicks. | NFR-07, UX-2 | end-to-end test |
| LD-N8 | Learnability | At least 4 of 5 new learners find and open their first task without help | UX-3, UX-12 | usability test |
| LD-N9 | Consistency | One theme and shared components. The same term always means the same thing (module, task, attempt, feedback). | UX-4 | UI review against the glossary |
| LD-N10 | Responsive | Dashboard, lessons, progress and feedback work from a 360 px phone to desktop. The workspace editor is desktop/tablet only. | UX-5 | test at 360 / 768 / 1280 px |
| LD-N11 | Error handling | Every failed request shows a clear message and a retry option. Nothing the learner did is lost. | UX-7 | tests with the API stopped |
| LD-N12 | Status visibility | Loading, submission and assessment statuses are always shown | UX-11 | UI review |
| LD-N13 | Integrity | Published task versions can't be changed | COURSE-07 | DB trigger plus a test |
| LD-N14 | Traceability | Progress and feedback point to the exact task version and submission | NFR-06 | data model review (Stage 2) |
| LD-N15 | Maintainability | `courses`, `progress` and `diagnostics` own their tables. Interfaces are documented (OpenAPI, content schema). | NFR-09, ADR-001 | review plus `import-linter` |
| LD-N16 | Freshness | v2: a release appears within 5 s if the dashboard is open, otherwise on next load | UX-11 | test |
| LD-N17 | Human-centred design | A wireframe prototype is reviewed with learners before the v1 UI is built. A usability test happens before each release. | UX-12 | test notes in the repo |

---

## 7. Constraints

- React, TypeScript and MUI (frontend). FastAPI and PostgreSQL 16 (backend). This is the existing code base.
- Modular monolith (ADR-001). The dashboard is served by the `api` process. No new deployable is needed.
- Python content only (COURSE-08 is Future).
- Course content is seeded from files. There's no authoring UI (COURSE-02 is out).
- Same-origin cookie authentication (SDD §13.1).
- One developer for now.

---

## 8. Out of scope

| Item | Why |
| --- | --- |
| COURSE-02 (authoring UI), SKILL-08, AGENT-05 | Grey rows in the PRD: not requirements |
| FS-01 advanced adaptive learning, COURSE-08 other languages | Future |
| PAY-01..05 subscriptions and payments, PAY-06 pricing page | Future / Could, and not part of the dashboard |
| Interview-prep section (mock tests, mock interviews) | PRD "Future scope" (paid) |
| The editor, autosave, test runs, submit action, snapshots (LEARN-02/03/04/06/13/14) | Belong to **Workspace**. The dashboard only links to it (LD-F9, LD-F11) and shows history (LD-F12). |
| Advisor features (VIS-*, REVIEW-01..06/09..11, COURSE-11) and assessment internals (AGENT-*, EXEC-*, EVAL-*) | Other parts of Dozly |

---

## 9. Assumptions and estimate

| # | Assumption | If wrong |
| --- | --- | --- |
| A1 | About 200 learners in the cohort | redo the estimate below |
| A2 | One course for now. The data model still allows several. | — |
| A3 | Milestone tasks use the same limit as graded tasks (3 per day). The PRD doesn't say. | change the default in the attempt policy |
| A4 | "Per day" means a calendar day in the course timezone (e.g. Europe/Berlin), resetting at midnight | limits reset at a surprising time |
| A5 | Learners may see rubric criteria and weights, but not scoring internals | remove them from the task page (LD-F8) |
| A6 | v1 has no live updates. Data refreshes when the browser tab regains focus. Live updates (SSE) come in v2. | add SSE earlier |

**Estimate.** NFR-04 asks for targets "under an agreed workload". This is that workload.

```
Learners           200
Content            9 modules, ~30 lessons, ~30 tasks, ~300 KB of Markdown
Average traffic    200 learners × 10 visits/day × 3 API calls = 6,000 requests/day ≈ 0.07 req/s
Peak               the whole class opens it within 5 min: 200 × 3 / 300 s ≈ 2 req/s
Progress rows      200 learners × 30 tasks = 6,000 rows
```

**Conclusion:** one API process and one Postgres instance handle this easily. The design needs no cache, no CDN, no read replicas and no pagination on the course map. It should focus on correctness, security and clarity.

---

## 10. Decisions (agreed 2026-12-07)

| # | Decision | Options considered | Agreed | Why |
| --- | --- | --- | --- | --- |
| 1 | When is a module completed? | (a) all tasks passed · (b) all graded and milestone tasks passed, practice optional · (c) the milestone task passed | **(b)**, with the final project counting as required → BR-12 | FINAL-08 and the certification rule focus on required modules and milestone tasks. Practice tasks get automatic, tool-only feedback (SDD D4), so they shouldn't block progress. |
| 2 | What can a learner see of a locked module? | everything · titles only · title, topic, purpose and the missing prerequisite | **Title, topic, purpose and the missing prerequisite** → BR-13 | Learners see what's coming without skipping ahead. |
| 3 | Task prerequisites (PRD §3.2 lists them per task) | enforce per task · display only | **Display only** → BR-14 | One unlocking mechanism (modules, COURSE-06) instead of two. |
| 4 | Registration and enrolment | open self-registration · self-registration with a course code · admin creates accounts | **Self-registration with a course code** → BR-15 | Meets AUTH-01 without letting anyone on the internet sign up to the demo server. The admin can still deactivate accounts (AUTH-04). |

---

## 11. Traceability: every learner-related PRD item

| PRD item | Covered by |
| --- | --- |
| Objectives 1, 2, 3, 5, 7, 8 | LD-F3–F8, LD-F18–F21, LD-F6, LD-F15, LD-F10–F11, LD-F17 |
| AUTH-01 / 02 / 04 | LD-F1, LD-F2 |
| AUTH-03, NFR-01 | BR-6, LD-N2 |
| AUTH-05 | LD-F1, BR-15 (the course code enrols the learner). The advisor side is elsewhere. |
| COURSE-01 / 04 / 10 | LD-F8, BR-4 |
| COURSE-03, PRD §3.1 | LD-F3, LD-F17, §1.2 |
| COURSE-05 | LD-F6, LD-F8 |
| COURSE-06 | LD-F4, LD-F5, BR-1 |
| COURSE-07 | BR-3, LD-N13 |
| COURSE-09 | LD-F4, LD-F20, BR-2 |
| PRD §3.2 task fields | LD-F8 (learner-visible fields), BR-4 (hidden ones), §10 decision 3 (prerequisites) |
| SKILL-01..05, PRD §2.3 business rule and acceptance | LD-F18–F20, BR-2, BR-9 |
| SKILL-06 / 07 | LD-F21 |
| LEARN-01 | LD-F6, LD-F7 |
| LEARN-05 | LD-F8 shows the permitted assistance. Enforcement is in Workspace. |
| LEARN-07 | LD-F12, LD-F15, LD-F16 |
| LEARN-08 / 10 | LD-F13, BR-7 |
| LEARN-11, PRD §2.4 retry rules | LD-F14, BR-8 |
| LEARN-09, FINAL-08 | LD-F10 |
| LEARN-12 / 14 | LD-F11 |
| LEARN-02 / 03 / 04 / 06 / 13 | Workspace (§8). Linked by LD-F9 and LD-F11. |
| REVIEW-07, NFR-12 | BR-5, LD-F15 |
| REVIEW-08, EXEC-06 | LD-F15 |
| PRD §2.8 approval depends on policy | BR-11 |
| FINAL-01 | LD-F17 |
| FINAL-09 / 10, certification rule | LD-F22, BR-10 |
| NFR-03 / 04 / 05 / 06 / 07 / 08 / 09 | LD-N5, LD-N1, LD-F12, LD-N14, LD-N7, LD-N6, LD-N15 |
| UX criteria 1–12 | 1 → LD-N6 · 2 → LD-N7 · 3 → LD-N8 · 4 → LD-N9 · 5 → LD-N10 · 6 → LD-N1 · 7 → LD-N11 · 8 → LD-F15 · 9 → LD-F11, LD-F20–F21 · 10 → LD-N2–N5 · 11 → LD-F12, LD-N12, LD-N16 · 12 → LD-N8, LD-N17 |
| Grey and Future items, PAY-*, interview prep | §8 |

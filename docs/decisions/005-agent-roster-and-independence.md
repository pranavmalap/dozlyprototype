# ADR-005: Agent roster, structured contracts and reviewer independence

- Status: Proposed (revised 2026-12-06 after checking the official course description and slides)
- Date: 2026-12-06

## Context
The official course description requires "at least 8 interacting agent roles plus independent reviewer agents", and the lecture slides show 9 assessment dimensions (correctness, maintainability, test-coverage, style-lint, architecture, documentation, performance, process-review, security). The PRD leaves open whether the Planner counts. Team comment: exclude Planner and reviewers. AGENT-04/06/08/16 require structured findings and genuine, evidence-based challenge.

## Decision
- Specialists (9), one per slide dimension: Correctness, Test Analysis (test-coverage), Security, Maintainability, Style & Lint, Architecture, Documentation, Performance, Process Review. Plus Planner, Evidence Reviewer and Consistency Reviewer = 12 roles, which meets the requirement under any interpretation. Consolidator is a mostly deterministic node.
- Agents return an explicit `rationale` field (not hidden chain-of-thought) to satisfy "rationale inspectable".
- Everything agents produce is a versioned artifact referenced by trace events ("track artifact versions in traces").
- Specialists are data-defined (`agent_definitions`) and run by one generic node, so custom roles and workflow templates (Nice to have) need no new code paths.
- Every agent consumes `AgentInput` and must return Pydantic-validated `AgentOutput`. Findings carry criterion, kind (confirmed/suspected/missing_evidence/not_applicable), severity, locations and evidence refs. Locations are validated against the snapshot deterministically.
- Collaboration happens only through shared state (reducers) and typed `HandoffRequest`s routed by the orchestrator. There are no direct agent-to-agent calls.
- Reviewers receive the finding, cited code and observations, but not the specialist's reasoning or any agreement framing. Their verdicts are stored as `challenges` and never overwrite findings. Resolution follows explicit evidence rules, not voting. Verification loops are bounded (2 rounds, 10 sandbox jobs per run).
- `RunConfig.mode` (`tools_only`, `single_agent`, `independent`, `collaborative`) selects the graph variant for the scientific evaluation.

## Consequences
- New agents are cheap to add (same contract plus `@recorded` decorator).
- Cost is higher than a single agent. It is measured per run and reported in the evaluation.

## Alternatives considered
- Free-form agent chat (e.g. group chat): hard to trace, test and visualise, and loops are hard to bound.
- Majority voting among reviewers: rejected by Research Part 3. Agreement is not evidence.

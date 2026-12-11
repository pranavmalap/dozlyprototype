# ADR-004: Ephemeral, network-less Docker containers for learner code

- Status: Proposed
- Date: 2026-12-06

## Context
EXEC-01/03 and NFR-02 require isolated execution with CPU, memory, time and access limits. Learner code is untrusted.

## Decision
- A dedicated `sandbox-worker` consumes `sandbox.jobs` and starts one fresh container per job from a pinned runner image with tools and approved dependencies preinstalled.
- Flags: `--network none --read-only --tmpfs /work --tmpfs /tmp --user 10001 --cap-drop ALL --security-opt no-new-privileges --memory/--memory-swap --cpus --pids-limit`, wall-clock kill, no env secrets, no Docker socket, **no bind mounts**.
- Files go in as a tar on stdin, results come out as one bounded JSON document on stdout. Bind-mounting a worker-local temp dir doesn't work when the worker itself runs in a container with the host's Docker socket, because the daemon resolves mount paths on the host.
- Learner pytest configuration (`conftest.py`, `pytest.ini`, …) is removed before the run. Test results are treated as evidence, not an automatic grade, because in-process tampering can't be fully prevented.
- The worker holds no DB credentials or LLM keys. It fetches job bundles through an internal endpoint with a short-lived job token.
- Outcomes are classified as `completed | timeout | memory_exceeded | runtime_error | infra_error`. Infra errors are retried and never attributed to the learner.

## Consequences
- Good isolation for a prototype, plus reproducible tool versions.
- Docker is not a hard kernel boundary, and the worker's Docker access is root-equivalent on its host. Document this honestly. Hardening path: gVisor (`runsc`), Linux hosts only.
- Tasks must be testable offline with a fixed dependency set (SQLite instead of Postgres inside the sandbox).
- Container startup adds roughly 1–2 s per job, which is acceptable.

## Alternatives considered
- Running code in the API or orchestrator process with `subprocess` and resource limits: unacceptable risk.
- Firecracker microVMs: stronger isolation, too much setup for the timeline.

# DenkByte

Dozly is our assessment and code-review platform for self-paced coding courses. Learners submit code, a set of agents checks it, and an advisor sees what each agent concluded and why (the evidence, where agents disagreed, what was verified) before anything reaches the learner.

> Company website (marketing): separate repo `denkbyte-website` / [denkbyte.netlify.app](https://denkbyte.netlify.app/). This repository is the **product**.

## Status

This branch holds the **Pitch 3 prototype** (AG-21). It runs one course module end to end:

1. Lena Hoffmann works on M6 "Secure Product Search", runs the visible tests and submits.
2. Two agents, a Planner and a Reviewer, assess the submission in a LangGraph graph. The Reviewer can ask for an extra test before it confirms a finding (at most two rounds).
3. Dr. M. Weber watches the run live in the advisor control room, reads the evidence, edits feedback and approves.
4. Only then does Lena see her feedback, linked to the lines in her code, with a practice task.

What's real and what's mocked is listed below and on the "About this prototype" page (footer link in the app).

## Quick start (Docker)

```bash
cp .env.example .env
docker compose up -d --build
npm run seed     # or: make seed / docker compose exec api python -m app.seed
```

| Service | URL |
| --- | --- |
| Web (learner / advisor) | http://localhost:5173 |
| API docs | http://localhost:8000/docs |
| API health | http://localhost:8000/health |
| API ↔ DB | http://localhost:8000/health/db |
| API via web proxy (what the browser uses) | http://localhost:5173/api/health |
| Postgres | `localhost:5432` (user/pass/db: `denkbyte`) |

If port 5432 is already taken on your machine (another project's Postgres), set `POSTGRES_PORT=5433` in your `.env` and change the port in `DATABASE_URL` to match.

The API creates its tables on startup. The seed wipes the prototype schemas and puts the demo back in its starting state, so run `npm run seed` (or `make seed` where you have make) before every demo. Windows has no `make` out of the box.

Stop with `docker compose down` (add `-v` to drop the database volume too).

## Demo script (about 8 minutes)

Login is a list of two people, no passwords: **Lena Hoffmann** (learner, starts with nothing done) and **Dr. M. Weber** (her advisor). Use two browser windows (one private) so both stay signed in.

1. **Lena**: the course page starts at M1, everything after it is locked. Open M1, write the two functions (or just click Run tests to see them fail first). When all tests pass the module is done and M2 opens. M1 to M5 are small practice tasks like this, finished modules stay open if you want to go back. M4 is optional and doesn't block M5. Each passed practice task also goes to the Planner and the Reviewer for a short code review (unnamed numbers, missing docstrings), which lands in the advisor's queue.
2. At **M6, Secure Product Search**, paste the code from `content/python-secure-web/demo-submissions/lena_search.py` into the editor. It has a SQL injection on line 18 and an off-by-one in the price filter.
3. **Run tests**: 2 pass, `test_max_price_is_inclusive` fails. The draft saves on its own ("Draft saved 14:32"). Click **Submit for grading**: the counter drops to "2 of 3 graded submissions left today" and the status says it's being reviewed.
4. **Dr. M. Weber**: the queue lists Lena's run. Open it.
5. Watch the graph: Ingest runs the tests, the Planner reports the `<` vs `<=` bug and a possible SQL injection on line 18, the Reviewer asks for an extra test on the injection, Verify runs it (all 5 products come back for `' OR '1'='1`), and the Reviewer confirms. **Planner** and **Reviewer** are the two agents, their cards on the left show status, times and output. Switch to **Timeline** for the same thing as milestones; "Show raw logs" has every event.
6. Click the SQL injection finding: the right panel splits the AI interpretation from what the tools actually observed.
7. Open **Report**, edit the SQL feedback line, then **Approve and release to Lena**.
8. Back as **Lena**: the submission links to the feedback with code excerpts, fix hints and the practice task. 45/100 is below the pass mark of 60, so M6 stays open. Fix the two bugs, submit again, and once the advisor approves a score of 60 or more, M7 opens and the skill bars on the Progress page go up.

**Skills report:** as Dr. Weber, open **Learners**, then Lena. The page shows her modules, test runs, skill levels against the diagnostic, and every code review. **Generate skills report** drafts a report from that data (summary, strong points, what to work on, next steps). Edit it, add a note, **Share with the learner**, and Lena finds it under Progress. Both sides can print it or save it as a PDF.

To show the failure path, set `DEMO_FAULT=reviewer` (one bad answer, retried and recovered) or `DEMO_FAULT=reviewer:fail` (the Reviewer never answers validly, the advisor sees a **Retry** button) in `.env` and run `docker compose up -d` before submitting.

`tests/end-to-end/demo_flow.py` walks M1 to M6 and the advisor steps against the API and checks the event sequence. Run it right after a reseed with `python tests/end-to-end/demo_flow.py --base http://localhost:5173/api` (needs `httpx`), then reseed again.

## What's real, what's mocked

| | Prototype | Real system |
| --- | --- | --- |
| Agents | Planner and Reviewer, LangGraph, conditional verify loop (AGENT-07), output validated with Pydantic and retried once (AGENT-12) | Nine agents, the other seven show up as dashed "planned" nodes in the graph |
| LLM | Deterministic mock built from the test results and AST checks. Set `SAIA_API_KEY` in `.env` to use the GWDG SAIA endpoint instead | SAIA / other providers |
| Sandbox | `pytest` in a subprocess with a temp dir and a timeout (`services/orchestrator/dozly_orchestrator/sandbox.py`). **Not isolated.** | Docker sandbox runner, no network, CPU/memory limits (EXEC-01, EXEC-03) |
| Events | Postgres `assessment.events` table with a per-run sequence, pushed to the browser over SSE from an in-process hub | Same event shape; Kafka between services, Postgres → SSE for the dashboards |
| Checkpoints | LangGraph Postgres checkpointer (SQLite or memory via `CHECKPOINTER`) | Same |
| Login | Pick a person, signed session cookie | University SSO |
| Content | M1 to M6 have real tests (M1 to M5 are practice tasks checked by tests alone, M6 goes through the agents). M7, M8 and the final project are listed only | Full course |

### Why no Kafka in the prototype

The dashboard events go straight from the orchestrator into Postgres and out over SSE. For a single-process demo Kafka would only add a broker to keep alive and a consumer between two things that already share a database. The event format (`event_id`, `run_id`, `sequence`, `event_type`, `agent_id`, `timestamp`, `payload`) is the one we plan to publish, and decision 003 still holds for jobs between services. The optional Kafka container (`docker compose --profile kafka up -d`) is left in the Compose file for the later phases.

## Known limitations

- Tables are created with `create_all`, no Alembic migrations yet.
- The SSE hub lives in the API process, so it only works with one API worker.
- The test sandbox is a subprocess on the API container. Don't point this at untrusted code.
- Skill bars on the progress page come from the seeded diagnostic and don't change after feedback yet.
- The web bundle is one 1.6 MB chunk (Cytoscape and CodeMirror). Fine for a demo, we'd split it before going further.

## Local development (without building web/api images)

```bash
# 1) Database only
docker compose up -d postgres

# 2) API (needs the orchestrator package too)
cd apps/api
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS/Linux
pip install -r requirements.txt
pip install -e "../../services/orchestrator[postgres,sqlite]"
uvicorn app.main:app --reload --port 8000

# 3) Web (new terminal)
cd apps/web
npm install
npm run dev
```

Orchestrator tests: `cd services/orchestrator && pip install -e ".[dev,sqlite]" && pytest`.

## Stack

| Layer | Technology |
| --- | --- |
| Frontend | React + TypeScript + MUI, TanStack Query, Cytoscape.js, CodeMirror |
| Backend API | Python + FastAPI |
| Agents | LangGraph (`services/orchestrator`) |
| ORM | SQLAlchemy (+ Alembic later) |
| Database | PostgreSQL 16 |
| Live updates | Server-Sent Events |
| Local env | Docker Compose |

## Repository layout

```text
DenkByte/
├── apps/web/                 React learner + advisor UI
├── apps/api/                 FastAPI, models, runner, seed
├── services/orchestrator/    LangGraph graph, Planner, Reviewer, sandbox stand-in
├── content/                  Course and the M6 task (tests, probes, demo submissions)
├── tests/end-to-end/         Demo flow check
├── infra/
├── docs/                     Architecture, decisions, prototype notes
└── docker-compose.yml        postgres + api + web (+ optional kafka)
```

## Workstreams

| Workstream | Owns |
| --- | --- |
| Frontend | `apps/web` |
| Backend / API | `apps/api` |
| Agent system | `services/orchestrator` |
| Kafka and workers | `services/workers` |
| Sandbox | `services/sandbox-runner`, `sandbox/images` |
| DevOps | Compose, CI, `infra/` |

# 🎫 Ticket Triage Swarm

A support-triage system built for _The Talent Hack_ (Deutsche Telekom Digital
Labs — AI Full Stack Engineer). It runs in **two modes** that share one brain:

1. **Real-time streaming support** — for a huge live event (a FIFA final on a
   MagentaTV-style service). Millions watch; the same issue is reported thousands
   of times per second. The system **correlates** those into one incident,
   resolves it **once**, and pushes the answer to every affected viewer live.
   → **[docs/STREAMING.md](docs/STREAMING.md)** · measured: **20,000 reports → 5
   incidents → 99.98% of the triage work removed.**
2. **Batch triage** — a batch of tickets in, a **Supervisor agent** classifies
   each and routes it to a **bounded Specialist agent** (billing / network /
   retention) that resolves or escalates. Output is a batch report.

> **The core idea (both modes):** _Code makes every decision. The LLM only writes
> the sentence._ Predictable, testable, and easy to explain line by line.

---

## Why this is a real multi-agent system (not a chatbot with if-statements)

Built as a **LangGraph supervisor graph**:

1. **A routing decision** — the supervisor agent picks one of three teams.
2. **Bounded specialist agents** — each knows one domain and cannot re-classify.
3. **A handoff** — a LangGraph conditional edge routes to exactly one specialist per ticket.

Each specialist agent pairs a **deterministic domain decision** with
**LangChain-powered** natural language — so every decision stays **auditable and
explainable** while the customer-facing text reads naturally.

---

## Architecture at a glance

```
Frontend (React + TS)  ──POST /api/v1/triage/run──▶  FastAPI
                                                     │
                                                 Orchestrator ── for each ticket ──▶ Supervisor.classify()  ──▶ LLM (1 JSON call)
                                                     │                                        │
                                                     ▼                          billing / network / retention
                                              BatchReport  ◀── TriageResult ◀── Specialist.handle()  ── reads ──▶ DataRepository (4 CSVs)
                                                                                     └ (billing & retention use 1 LLM call to phrase only)
```

- **Supervisor** (`agents/supervisor.py`) — the **only** place classification happens.
- **Specialists** (`agents/billing.py`, `network.py`, `retention.py`) — deterministic decision + at most one phrasing LLM call.
- **Graph** (`graph.py`) — the **LangGraph** `StateGraph` wiring supervisor → specialist nodes.
- **DataRepository** (`data/repository.py`) — hides the CSVs behind typed getters.
- **LLM provider** (`llm/`) — a **LangChain** adapter for **Grok / OpenAI / Ollama** (tests use an offline fake, so no key is needed to run them).
- **Orchestrator** (`orchestrator.py`) — drives the graph, writes the audit trail, builds the report.

Real-time streaming mode: [docs/STREAMING.md](docs/STREAMING.md) ·
Full details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) ·
Design spec: [docs/DESIGN.md](docs/DESIGN.md) ·
Task plan + tests: [docs/TASKS.md](docs/TASKS.md) ·
Error & validation contract: [docs/ERROR-HANDLING.md](docs/ERROR-HANDLING.md) ·
Observability & auditing: [docs/OBSERVABILITY.md](docs/OBSERVABILITY.md) ·
How to test: [docs/TESTING.md](docs/TESTING.md) ·
CI/CD: [docs/CICD.md](docs/CICD.md).

---

## Where the deterministic logic vs. the LLM lives (the interview answer)

| Component | Decision made by | LLM used for |
|-----------|------------------|--------------|
| Supervisor | LLM classification, validated in code | pick 1 of 3 categories (strict JSON) |
| Billing | **plain math**: this month vs. avg of prior 3 | phrase the explanation only |
| Network | **plain lookup**: keyword → fix | nothing (pure) |
| Retention | **plain rule**: tenure / plan value | draft the loyalty offer only |

If the LLM fails, the **decision is unaffected** — specialists fall back to a
template sentence, and the whole batch still completes.

---

## Quick start

### 1. Backend (real LLM, no API key — via local Ollama)

```bash
# one-time: install Ollama (https://ollama.com) and pull a model
ollama pull mistral

cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # LLM_PROVIDER defaults to "ollama"
uvicorn app.main:app --reload   # http://localhost:8000
```

> No Ollama? Point `.env` at a hosted provider instead (`LLM_PROVIDER=grok` +
> `XAI_API_KEY`). The unit tests need neither — they use an offline test double.

Run the whole batch from the terminal (no server needed):

```bash
python -m scripts.run_batch_cli
```

Try the **real-time streaming mode** (with the server running) — fire a burst and
watch it collapse into a few incidents:

```bash
curl -s -X POST localhost:8000/api/v1/stream/simulate \
  -H 'content-type: application/json' -d '{"stream_id":"fifa-final","count":20000}'
```

Run the tests:

```bash
pytest -q
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev                     # http://localhost:5173 -> click "Run Triage"
```

---

## Choosing an LLM provider

Edit `backend/.env`. All three real providers use the same OpenAI-compatible adapter:

| `LLM_PROVIDER` | Needs | Example model |
|----------------|-------|---------------|
| `ollama` | Ollama running locally (no key, **default**) | `mistral:latest` |
| `grok` | `XAI_API_KEY` | `grok-2-latest` |
| `openai` | `OPENAI_API_KEY` | `gpt-4o-mini` |

Keys are read from the environment only. `.env` is git-ignored; `.env.example`
shows the shape without secrets.

---

## Sample output

15 tickets → **10 resolved / 5 escalated** (billing 3/2 · network 4/1 · retention 3/2).
The exact expected table is in [docs/DESIGN.md](docs/DESIGN.md#6-expected-output-deterministic--verified-against-the-csv-data).

---

## Project layout

```
backend/
  app/            # config, models, data repo, llm providers, agents, orchestrator, api
  scripts/        # data generator + CLI batch runner
  tests/          # offline unit tests (test-double LLM) + opt-in real-LLM tests
frontend/         # React + TypeScript (Vite): button + results table + summary
docs/             # DESIGN, ARCHITECTURE, TASKS, CICD
.github/workflows/ci.yml   # lint + tests + frontend build on every push/PR
```

---

## Tech stack

Python · FastAPI · Pydantic · **LangGraph** (agent orchestration) · **LangChain**
(LLM calls) · pytest · React · TypeScript · Vite · GitHub Actions.
# Ticket-Triage-Swarm

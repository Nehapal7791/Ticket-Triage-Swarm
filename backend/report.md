# Backend Review — Ticket Triage Swarm

## Groq migration (done)

Swap grok → groq. Changed:

- [app/config.py](app/config.py) — add `groq_api_key` field.
- [app/llm/factory.py](app/llm/factory.py) — add `"groq": ("https://api.groq.com/openai/v1", "groq_api_key")` to `_PROVIDERS` map. Grok entry kept, not asked to remove.
- [.env.example](.env.example) — doc groq option + model name.
- [.env](.env) — `LLM_PROVIDER=groq`, `LLM_MODEL=llama-3.3-70b-versatile` (was `grok` + `mistral:latest`, wrong pair — mistral not a grok/groq model, would've 404'd). `GROQ_API_KEY` already present in file.
- [tests/test_llm.py](tests/test_llm.py) — added groq build/no-key tests mirroring grok's.

No client-library change needed. [app/llm/openai_compatible.py](app/llm/openai_compatible.py) already uses `langchain_openai.ChatOpenAI` (OpenAI SDK under the hood) with pluggable `base_url` — Groq exposes an OpenAI-compatible endpoint, so it drops straight in. This is the one adapter for grok/groq/openai/ollama; only base_url+key+model differ.

Full suite run: 62 passed, 2 skipped.

## Architecture

Deterministic-core / LLM-at-the-edges, applied consistently and correctly:

- `BillingSpecialist`, `RetentionSpecialist`, `NetworkSpecialist` decide resolve/escalate with pure arithmetic/rules. LLM only phrases an already-computed sentence, wrapped in try/except that falls back to a template — an LLM outage never changes a decision.
- `Supervisor.classify` is the only classification point: strict-JSON LLM call, validated against `Category` enum, keyword fallback on malformed output. Good boundary discipline — untrusted model output never reaches business logic unchecked.
- `graph.py` / LangGraph supervisor pattern is a thin routing shim over the existing agent objects — doesn't leak framework concerns into the agents.
- `Orchestrator.route` measures LLM usage via before/after snapshot diff and writes one `AuditRecord` per ticket — solid explainability trail.
- `IncidentAggregator` for the streaming path clusters by `(stream_id, tag)` so the LLM is called once per distinct incident regardless of report volume — correctly designed for the 5000-report simulate endpoint.

## Findings

**1. `Orchestrator.route` usage-delta comment is a real footgun, not just a comment.**
[app/orchestrator.py:35-39](app/orchestrator.py#L35-L39) — snapshot-diffing `self._provider.snapshot()` around `self._graph.invoke(...)` only gives correct per-ticket stats because `run_batch` calls `route` sequentially in a loop. Since `LLMStats` lives on the single shared provider instance, any future concurrent/async batch (or the FastAPI endpoint being changed to run tickets in parallel) silently corrupts every ticket's attributed token/latency count with no error raised. Comment flags it but nothing enforces it — worth a note in `run_batch` too, or move to per-call return values instead of ambient shared-state diffing.

**2. `app.state.support` built with a possibly-`None` LLM, silently.**
[app/main.py:37-40](app/main.py#L37-L40) — if `get_llm_provider` throws (bad `.env`, e.g. exactly the grok/mistral mismatch that was in this repo until today), it's swallowed and `stream_llm=None`. The app boots looertly fine and only degrades at the first `handle_report` call (falls back to unphrased template — see `SupportService._phrase`). Reasonable failure mode for a hackathon demo, but there's zero startup-time visibility into *why* the LLM is off — no log line in that except branch. One-line `logger.warning("stream LLM unavailable: %s", exc)` would save a debugging session later.

**3. `/api/v1/stream/simulate` accepts unbounded `count` from request body with no cap.**
[app/main.py:148-155](app/main.py#L148-L155) — `count = int(body.get("count", 5000))`. No upper bound, no auth. Fine for an internal demo endpoint; if this backend is ever exposed publicly this is a trivial resource-exhaustion vector (each iteration does `await support.handle_report(...)`, cheap but unbounded). Flagging only because it's a `POST` with no guard — not urgent for current scope.

**4. Groq/xAI/OpenAI keys all loaded into `Settings` even when unused.**
Not a bug — `getattr(settings, key_attr, "")` in the factory only reads the one relevant key — but `.env` has three provider keys sitting side by side in a hackathon repo likely to be pushed to GitHub. `.env` is presumably gitignored (not verified here); worth confirming before any commit given a real Groq key is currently in that file.

## Nothing else stood out

Test coverage is good (repository, billing/network/retention specialists, supervisor, graph orchestrator, audit, streaming API, incident aggregator all have dedicated test files). Error envelope (`main.py`'s `TriageError`/`RequestValidationError`/generic `Exception` handlers) is centralized and consistent. No dead code, no obvious duplication across the three specialists worth extracting — they're deliberately similar-shaped, not copy-paste bloat.

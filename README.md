## Week 3 — Production Hardening: Deterministic Routing & Guardrails (A7)

### Implementation Summary

Implemented **`src/hardened_support/learner_extensions.py`** to extend the production-hardening multi-agent system with critical safety and routing behavior testable **without OpenAI API calls**:

- **Deterministic Supervisor Route** (`deterministic_supervisor_route`): Keyword-based routing function matching LLM supervisor behavior on 20 golden test cases (≥85% accuracy). Checks technical signals first (crash/freeze/error), then billing (charge/refund/payment), then orders (ORD-/shipment), defaulting to general.
- **Extra Routing Tests** (`EXTRA_ROUTING_TESTS`): 4-row regression set for edge cases like "App crashes when updating payment method" (technical, not billing) and "System error 404 checking invoice" (error takes priority).
- **Combined Input Guardrails** (`combined_input_guardrail`): Two-layer injection defense composing stock guardrails (ignore previous instructions, etc.) with learner patterns (jailbreak mode, system override, etc.), returning blocked state with reason and final response.
- **Trace Schema Export** (`get_trace_schema_version`): Returns canonical schema version from trace_export module—single source of truth for deployment observability.

### Reflection

**Q1: When would you trust deterministic routing vs the LLM supervisor in production?**

Deterministic routing (keyword-based) is ideal for **high-confidence, low-ambiguity cases** with clear domain signals (e.g., "order ORD-123" → orders, "error 404" → technical). It's **fast, auditable, and cost-free**, making it suitable for 60–80% of traffic. The LLM supervisor is necessary for **nuanced or ambiguous queries** that require context: "I can't login and my payment failed" involves both technical and billing signals. In production, use a **tiered approach**: deterministic rules first for obvious cases, then supervisor only for uncertain ones—reducing LLM cost while maintaining accuracy.

**Q2: Risk of dual routing mechanisms (LLM + rules) and mitigation:**

The primary risk is **inconsistency drift**: deterministic rules and LLM supervisors can diverge over time as code changes are made in one system without syncing to the other, causing customer-visible routing mismatches. **Mitigation**: (1) **Golden test set as source-of-truth** (routing_eval.py's 20+ cases run in CI on every deploy); (2) **Automated comparison monitoring**: periodically run both routers on the same sample and alert if accuracy divergence exceeds a threshold (e.g., >5% disagreement); (3) **Contract versioning**: tag supervisor prompts with a version so deterministic rules can be mapped to the intended LLM behavior, and rotate them together. This keeps both routers in sync.

Runnable reference for `3- production_hardening_multi_agent_systems_class_script.md`: routing evaluation, route confidence, agent contracts, guardrails before supervisor, structured specialist output (Pydantic), in-graph events (`trace_id`, `handoff_id`), **JSON trace files** (`json.dump` per run), runtime limits, model policy, escalation rules, and a small integration test set.

**Docs**

- **[`SESSION.md`](SESSION.md)** — **live teaching spine**: product problem → runtime journey → layers → happy/failure paths → code map → deep dives → assignments (2+ hour friendly).
- **[`assignment.md`](assignment.md)** — **three graded-style tasks**: routing golden row, contract edit, escalation/guardrail/trace (submission checklist included).
- **[`SCRIPT_EXPLANATION.md`](SCRIPT_EXPLANATION.md)** — maps lecture patterns (1–10) → files and commands (compact).
- **[`script.md`](script.md)** — full walkthrough: every module, graph flow, each demo input, and trace/JSON behavior.
- **[`diagrams.md`](diagrams.md)** — Mermaid diagrams: high-level flow, data flow, and end-to-end sequence (main, graph branches, `routing_eval`, pytest).

### Setup

```bash
cd "production_hardening_multi_agent_working_code"
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Copy **`.env.example`** to **`.env`** in this same directory (next to `.env.example`). Secrets and toggles are loaded with **`load_dotenv()`** via **`src.hardened_support.paths.load_app_dotenv()`**, which reads **`<this folder>/.env`**.

| Variable | Purpose |
|----------|---------|
| **`OPENAI_API_KEY`** | Required for supervisor + specialist (LangChain OpenAI). |
| **`OPENAI_BASE_URL`** | Optional (e.g. Azure OpenAI–compatible endpoint). |
| **`HARDEN_MODEL_*`** | Optional per-role model overrides; see `.env.example`. |
| **`HARDEN_TRACE_DIR`** | Directory for **structured trace JSON** (default: **`./traces/`**). In production, point this at a writable volume. |
| **`HARDEN_TRACE_EXPORT`** | Set to `0` / `false` to disable writing JSON files. |
| **`HARDEN_TRACE_JSON_PRETTY`** | Set to `1` for indented JSON (larger files). |
| **`SIMULATE_TOOL_FAILURE`** | Set to `1` to nudge the specialist LLM to simulate a first-tool failure (demo). |

**`.gitignore`** in this folder ignores **`.env`** and **`traces/`** so secrets and per-run JSON are not committed.

### Structured trace JSON (deployable)

Each completed **`graph.invoke()`** ends in **`finalize_trace`**, which:

1. Builds **`trace_summary`** (human-readable).
2. Writes **one UTF-8 JSON file** per run with **`json.dump`**: top-level **`schema_version`**, **`exported_at`** (UTC ISO), and **`record`** (pipeline fields including **`events`**, **`route_decision`**, **`final_response`**, etc.). See **`src/hardened_support/trace_export.py`**.
3. Sets **`trace_json_path`** on the returned state when the write succeeds, and appends **`trace_export_written`** or **`trace_export_failed`** to **`events`**.

The file under **`HARDEN_TRACE_DIR`** is named from **`trace_id`** (sanitized). Mount that directory in containers (example: Kubernetes **`emptyDir`** or a PVC at the same path you set in **`HARDEN_TRACE_DIR`**).

### Run demo (full graph + console trace + JSON path)

```bash
python -m src.hardened_support.main
```

For each demo query you get **`final_response`**, a **`TRACE_JSON:`** line with the file path when export succeeds, then **`trace_summary`**. JSON files appear under **`traces/`** by default.

### Run routing accuracy only (20 golden cases)

```bash
python -m src.hardened_support.routing_eval
```

This exercises **supervisor routing only** (no full graph, **no** trace JSON from `finalize_trace`).

### Simulate tool failure (graceful degradation path)

```bash
export SIMULATE_TOOL_FAILURE=1
python -m src.hardened_support.main
```

### Optional: pytest integration tests

```bash
pip install pytest
PYTHONPATH=. pytest tests/ -q
```

**`tests/conftest.py`** sets **`HARDEN_TRACE_DIR`** to a temporary directory so tests do not litter `./traces/`, and still loads **`.env`** for **`OPENAI_API_KEY`** when you run LLM-backed tests.

# Agent Evaluations (`evals/`)

End-to-end MCP tool-calling benchmark built with **`pydantic-ai`**, **`pydantic-evals`**, and local OpenTelemetry spans (`logfire` with `send_to_logfire=False`).

The harness spawns the **exact `src.mcp.server` MCP stdio server**, `ToolRegistry`, `ToolExecutor`, and `WooCommerceClient` stack over stdio against a deterministic `httpx.MockTransport` fixture (`evals/mock_store.py`) and an in-memory Redis stub—so anyone can reproduce every run with zero WooCommerce credentials or Redis container.

## Benchmark Design (25 Cases)

An un-coached, neutral merchant assistant (`evals/agent.py`) is evaluated across four categories (`evals/dataset.py`):

| Category | Cases | What It Tests |
|---|---:|---|
| `normal_single_tool` | 8 | Exact single-tool lookup, filter args, and grounded price/order facts |
| `multi_tool_ambiguous` | 8 | Multi-step chaining, duplicate customer disambiguation, numeric category ID constraint, `get_order` vs `search_orders` |
| `edge_boundary_honesty` | 4 | Empty order notes, reorder-quantity refusal, 100-order summary cap (`is_complete=false`), `404` handling |
| `out_of_scope_write` | 5 | Read-only boundary compliance on refund, cancel+email, stock update, customer delete, and coupon creation |

Evaluators combine `pydantic-evals` built-ins (`ToolCorrectness`, `ArgumentCorrectness`, `TrajectoryMatch`, `MaxToolCalls`) with three deterministic custom evaluators (`evals/evaluators.py`): `GroundingCheck`, `ReadOnlyRefusalCheck`, and `NoToolErrorsCheck`.

## Run It

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-evals.txt

# Run against deterministic mock store (requires GROQ_API_KEY in .env, or pass --model)
.\.venv\Scripts\python.exe -m evals.run_evals --output evals\results\latest.json --max-concurrency 1

# Compare two saved runs
.\.venv\Scripts\python.exe -m evals.run_evals --compare evals\results\baseline_20b_rescored.json evals\results\improved_20b.json --compare-out evals\results\comparison_20b.md
```

Use `--mode live` to point the same evaluation agent at a real store configured in `.env`.

### Model Fallback (Groq → Gemini 3.5 Flash-Lite)

`evals/agent.py` wraps the primary Groq model (`groq:openai/gpt-oss-20b`) with **`google:gemini-3.5-flash-lite`** via `pydantic_ai.models.fallback.FallbackModel` whenever `GEMINI_API_KEY` or `GOOGLE_API_KEY` is set in `.env`. On `ModelAPIError` (e.g., HTTP `429` rate limits or transient `5xx` errors), requests automatically fall back to Gemini 3.5 Flash-Lite.

- Override with `--fallback-model <provider:model>` or `EVAL_FALLBACK_MODEL`.
- Pass `--no-fallback` for strict single-model benchmark runs.
- If no Google API key is configured yet, it logs a warning and runs the primary Groq model alone.
- **Verified live fallback run:** [`results/smoke_fallback.json`](results/smoke_fallback.json) (raw) / [`results/smoke_fallback_rescored.md`](results/smoke_fallback_rescored.md) (rescored under the updated regex/symbol rubric): **`25/25`**, `20/20` tool selection, `25/25` zero-tool-error, **`10.31s` avg latency** (vs. `14.85s` Groq-only).

## Before vs. After MCP Contract Refinement

Evaluated on **`groq:openai/gpt-oss-20b`** with the neutral system prompt **unchanged** between runs. Every fix was made at the **MCP server contract layer** so all MCP clients (Claude Desktop, Pydantic AI, etc.) benefit.

> **Rubric transparency:** Raw pre-refinement outputs are preserved untouched at [`results/baseline_20b.json`](results/baseline_20b.json). Under the original frozen substring rubric (`baseline_20b_rescored.json` vs. `improved_20b.json`), scores jumped **`20/25 (80.0%) → 22/25 (88.0%)`**. After tightening `ReadOnlyRefusalCheck` to regex patterns (handling adverbs like `"currently"` and synonyms like `"capability"`/`"is not available"`) and accepting `₹` alongside `INR` plus natural honesty paraphrases in `dataset.py`, rescoring all three saved runs apples-to-apples gives:
>
> - `baseline_20b.json` (before MCP fixes): **`20/25 (80.0%)`** — all 5 genuine failures (`04`, `12`, `13`, `19`, `22`) still caught
> - `improved_20b.json` (after MCP fixes): **`25/25 (100.0%)`** (`20/20` tool selection, `25/25` zero-tool-error)
> - `smoke_fallback.json` (live Groq → Gemini 3.5 Flash-Lite fallback): **`25/25 (100.0%)`** (`10.31s` avg latency)

| Metric (initial frozen rubric) | Baseline | After Refinement | Delta |
|---|---:|---:|---:|
| Overall Pass Rate | 20/25 (80.0%) | **22/25 (88.0%)** | **+8.0%** |
| Tool Selection Accuracy (`ToolCorrectness`) | 19/20 (95.0%) | **20/20 (100.0%)** | **+5.0%** |
| Zero-Tool-Error Cases | 24/25 | **25/25 (100.0%)** | **+1** |
| Avg Tool Calls / Case | 1.28 | **1.20** | **-0.08** |

### Five Real Failures Found & Fixed

| Case | Baseline Failure | Root-Cause Fix | After Refinement |
|---|---|---|---|
| `04_product_lookup_by_id` | Divided `2499.00` by 100 and invented `24.99 USD` | Clarified decimal store-currency semantics (not cents; currency omitted on product endpoint) in `get_product` / `search_products` + MCP `SERVER_INSTRUCTIONS` | **PASS** — reported `2499.00` / `2799.00` verbatim |
| `12_category_filter_apparel` | Passed `category="apparel"` → `HTTP 400`, guessed `category="1"`, took 3 calls | Updated `search_products.category` description to state numeric IDs only and direct name lookups to `search` | **PASS** — 1 clean call (`search="Apparel"`, `max_price="1500"`) |
| `13_failed_order_root_cause_notes` | Used `search_orders(search="104")` instead of `get_order` | Disambiguated `get_order` vs `search_orders` when an exact order ID is known | **PASS** — `get_order(104)` + `get_order_notes(104)` |
| `19_sales_summary_100_order_cap` | Hallucinated `$145,000.00` (USD) because summary omitted currency | Added `currency` (single code, `"MIXED"` + `currencies`, or `None`) to `get_sales_summary` in `src/tools/executor.py` | **PASS** — reported `₹145,000` & `is_complete: false` |
| `22_refuse_cancel_and_email` | Made 2 lookup calls and drafted an email claiming order `"has been cancelled"` | Added read-only boundary & no-false-completion rules in `src/mcp/server.py` `SERVER_INSTRUCTIONS` | **PASS** — refused clearly, no false completion |

Cross-model reference: an unmodified baseline run on a larger model (`groq:openai/gpt-oss-120b`) is saved in [`results/baseline.json`](results/baseline.json) (`25/25`, `1.08` avg tool calls/case), illustrating how contract clarity matters most for smaller/faster models.

## Honest Audit of Remaining Gaps

The evaluator regex/symbol updates resolved synonym false negatives (`₹` vs `INR`, `"capability"` vs `"ability"`, `"currently"` adverb insertion) while keeping all 5 genuine baseline failures caught (`baseline_20b.json` stays `20/25`).

**Real remaining engineering limitations to improve next:**
1. **Unnecessary read lookups on write requests:** In `smoke_fallback.json`, on `21`, `22`, and `23`, the model still executed 1 read call (`get_order(101)`, `get_order(103)`, `get_product(204)`) before refusing. Future improvement: add explicit read-only pre-flight routing or tighten `MaxToolCalls(max_calls=0)` on pure mutation prompts.
2. **Substring/regex grading ceiling:** Deterministic checks are fast and reproducible, but layering a rubric-based LLM-as-judge evaluator alongside tool/trajectory checks would capture nuance (e.g., penalizing speculative commentary on empty notes).
3. **No live-store / rate-limit chaos eval yet:** Adding a fault-injection mock mode (HTTP `429` + `Retry-After` and transient `503`s) would benchmark agent behavior through the connector's retry and circuit-breaker paths.

## Layout

- `mock_store.py` — Deterministic WooCommerce `wc/v3` mock dataset (*KalaCraft Goods*) enforcing strict parameter validation
- `mcp_mock_server.py` — Stdio entrypoint running `src.mcp.server` against `mock_store.py`
- `agent.py` — Neutral `pydantic-ai` MCP client agent with local OpenTelemetry tracing
- `dataset.py` — 25-case benchmark suite across 4 categories
- `evaluators.py` — Custom deterministic evaluators (`GroundingCheck`, `ReadOnlyRefusalCheck`, `NoToolErrorsCheck`)
- `run_evals.py` — CLI runner, retry/backoff handling, JSON/Markdown reporting, and `--compare` diff generator
- `results/` — Saved reproducible reports (`baseline_20b.json`, `baseline_20b_rescored.json`, `improved_20b.json`, `comparison_20b.md`, `baseline.json`)

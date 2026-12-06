# CLAUDE.md

Operating manual for any agent session working in this repo. Reference sections by number in chat (e.g. "see §4"); code, config and docs cite these numbers, so keep them stable. Status and history live in `DECISIONS.md`, not here.

**Parked (2026-11-30):** no new work until Ian's Aug 2027 review. Where it stands and how to resume: `~/projects/ideas/lists/parked.md`. The Sep 14–17 work was reviewed, fixed, merged and pushed to `master` on 2026-12-06 (74bd174); the project is frozen, see `ROADMAP.md` "Status: frozen".

## §1 — Project summary

`redline` is a scheduled SEC EDGAR monitoring system for a fixed 8-ticker watchlist. It performs structured analysis on new filings (10-K / 10-Q / 8-K / Form 4) by combining (a) quarter-over-quarter section diffs on MD&A, Risk Factors, Legal Proceedings, and Quantitative Disclosures About Market Risk, and (b) Form 4 insider-trading correlation against filing events on a ±14-day window. An event-driven DCF layer revalues the non-financial names from XBRL financials and 8-K guidance. Flagged events surface via Streamlit dashboards. The project is graded by an evals harness running against a locked, pre-registered set of historical filing events; scores are reported per-subsystem and globally.

It is a portfolio and resume project, so it should hold up when Ian walks someone through it.

### What this project is NOT

- **Not real-time.** EDGAR fair-access caps polling. Honest framing is "scheduled monitoring," 15-minute cadence.
- **Not a sentiment tool.** Sentiment on 10-Ks is weak signal and overdone. See §4 for full reasoning.
- **Not an alpha generator.** No trade-signal generation. This is an information-surfacing tool, not a quantitative strategy.
- **Not a trading system.** No order placement, no portfolio management, no broker integration.
- **Not universe-wide.** Fixed 8-ticker watchlist. Quality > coverage.

Push back on any framing that drifts these lines.

## §2 — Who Ian is

DS + Econ at Northeastern. Comfortable: Python, SQL, intermediate ML, basic web. Less practiced: production-grade pipelines, distributed-systems vocabulary, infra/deployment specifics.

**Skip explaining:** basic Python syntax, comprehensions, decorators (unless used in a specialized way), context managers; pandas / numpy basics; SQL joins, indexes, basic schema design; the LLM-as-judge concept, prompt-engineering fundamentals, structured outputs at a high level; what a 10-K / 10-Q / 8-K / Form 4 is in plain terms; Pydantic basics.

**Explain, with reasoning and not just mechanics:** non-obvious library APIs (especially `edgartools`); concurrency and locking specifics when they come up (SQLite WAL, retry-on-busy); Anthropic SDK specifics beyond basic chat completion (prompt caching, structured-output validation patterns, batch usage); why a specific test or design pattern fits here over the alternatives; tradeoffs in modeling decisions (anomaly-score variants, baseline windows, prompt-cache key design).

## §3 — How to talk to Ian

Be direct and opinionated. If a choice is wrong, say so; "it depends" is acceptable only when followed by "but in your situation, do X because Y." Reasoning is the value; code is the byproduct. Slower-and-correct beats faster-and-rework. Prefer prose to long bullet summaries, act on what was already requested without asking again, and end a reply when the answer is complete.

## §4 — Locked scoping decisions (do not relitigate)

These were debated, including a critical review pass. The reasoning is preserved here verbatim so future sessions can defend the choices.

1. **Drop pure sentiment as a headline feature.** Sentiment on 10-Ks is weak signal, overdone in retail-investor tools, easily dismissed at interview time. Lead with diff analysis instead.

2. **Diff analysis + insider-trading correlation are the differentiators.** QoQ/YoY delta on MD&A, Risk Factors, Legal Proceedings, and Quantitative Disclosures About Market Risk, with LLM summarization. Form 4 trades joined to filing events on a time window.

3. **Risk Factors are sticky.** Companies copy-paste them year over year with minor legal-counsel edits. This is the single biggest risk to the project's headline feature. The noise filter is therefore first-class architecture, not an afterthought.

4. **Insider-trading correlator has a base-rate problem.** Form 4 transactions happen weekly at large companies, mostly under pre-arranged 10b5-1 plans that are uncorrelated by design with then-current filings. The correlator must distinguish plan-driven from discretionary trades and define "anomalous" precisely, or it produces visually impressive but substantively meaningless output.

5. **Evals harness is required.** A locked set of historical filing events — 12 planned, 3 pre-registered so far (the remaining 9 deferred to a later phase) — each registered in a versioned file with a `locked_at` timestamp inside its entry. Cherry-picking structurally prevented. Eval is permanently locked — fresh events go in a separate "live operation log" for recent-activity demos, never into the graded eval.

6. **Small fixed watchlist (8 tickers, 4 sectors), not universe-wide.** Quality of analysis matters more than coverage.

7. **Honest framing.** "Scheduled monitoring," not "real-time." No alpha-generation claims in the README.

### Auto-push-back list

If a future session proposes any of these, push back and reference §4:

- Adding sentiment as a headline feature
- Expanding the watchlist beyond 8 tickers in Phase 1 or 2
- Adding fresh events to the graded eval
- Removing or watering down the three-stage noise filter
- Removing the 10b5-1 plan-trade filter from the correlator
- Generating buy/sell signals
- "Real-time" or sub-minute polling
- Universe-wide coverage

## §5 — Architecture summary

Five pipeline subsystems, plus replay/eval and a valuation layer:

1. **EDGAR poller** — 15-min cadence, watchlist-driven, SQLite state for last-seen accession numbers
2. **Filing fetcher + parser** — `edgartools`, structured section extraction, aggressive cache
3. **Diff analyzer** — three-stage filter (rule-based → cheap-role LLM gate → quality-role LLM summary)
4. **Insider-trading correlator** — Form 4 + ±14d join + 10b5-1 filter + three anomaly signals (deliberately not combined into one score; `ARCHITECTURE.md` §5) + LLM verdict
5. **Dashboards** — Streamlit, read-only against SQLite; alerts are Phase 2

- **Replay + eval harness** — replay mode shares code with the eval harness and serves both eval reproduction and demo polish.
- **DCF valuation layer** (`src/redline/valuation/`) — XBRL financials → FCF base → range DCF (bear/base/bull); a filed 8-K revenue-guidance figure can override year-1 growth through an immutable before/after revaluation. Covers the 6 non-financials only: unlevered-FCF DCF is wrong for banks (SCHW, KEY).

**Pipeline pattern:** status-driven, not worker-driven. Filings move `fetched → parsed → analyzed → flagged`. On failure, stay at current status with `last_attempted` and `failure_reason`; each poll cycle retries stale failures; after 3 retries → `failed_permanent`.

New subsystems follow the `run_once(config, conn, [client])` shape so they integrate cleanly with the eval harness. Prefer editing existing subsystem code over adding new modules.

See `ARCHITECTURE.md` for the full system diagram, subsystem internals, SQLite schema, and data flow walkthrough.

## §6 — Tech stack and commands

- **Python 3.11+** — modern type hints (`X | None`, `list[T]`); pattern matching available where it clarifies. CI runs 3.11 and 3.12.
- **SQLite** — single source of truth (state, content cache, transactions, diff results, flagged events, eval runs, LLM call log). One DB, no other persistence layers.
- **`edgartools`** — EDGAR access, pinned in `requirements.txt`. Quirks logged in `NOTES.md` §5.
- **LLM provider** — provider-agnostic: OpenAI and Anthropic behind one client (§9).
- **Streamlit** — dashboards. Read-only DB connection to avoid lock contention with the poller.
- **Pydantic v2** (stdlib `tomllib` for TOML, `python-dotenv` for secrets) — all config (watchlist, eval events, prompt templates) AND every LLM structured output. Validation is not optional.
- **pytest** — tests for substantive code paths only (see §7).
- **Hosting:** the poller runs locally against `data/redline.db`; two read-only demo dashboards run on Streamlit Community Cloud from committed snapshots in `data/` (README, "Live demos").

### Commands

`python` below means `.venv\Scripts\python.exe`; the system interpreter lacks the deps.

- Before pushing, run what CI runs (`.github/workflows/ci.yml`): `python -m ruff check .`, `python -m mypy src/redline`, `python -m pytest -q` (offline, no API key; CI fails under 70% coverage).
- One pipeline pass: `python -m redline.poller --once`, then `redline.fetcher`, `redline.diff.analyzer` and `redline.correlator.analyzer`, each with `--once`. `python -m redline.poller` alone runs the whole loop on the 15-minute cadence. The LLM stages spend real money, up to the cap in §9.
- Eval: `python -m redline.eval.harness --all` (or `--event <id>`); `python -m redline.eval.report` rewrites `EVAL.md` from `eval_runs`.
- Dashboards: `python -m streamlit run src/redline/dashboard/app.py` (disclosure monitor) or `src/redline/dashboard/valuation_app.py` (DCF).
- `python scripts/ui_check.py` — design-token and contact-address check across the tree; exit 0 is clean.

## §7 — Code quality bar

Standards for committed code:

- **Type hints everywhere.** Including return types. `from __future__ import annotations` allowed when it simplifies things.
- **Pydantic for structured data.** Config inputs, LLM outputs, internal data crossing subsystem boundaries.
- **Docstrings on public functions** (anything imported from another module). Internal helpers can skip if the name is clear.
- **No magic numbers.** Thresholds, windows, weights live in `config/settings.toml` or `RedlineConfig`. The only acceptable inline numbers are `0`, `1`, `-1`, and array indices.
- **No committed TODOs.** If something is incomplete, it belongs in `NOTES.md` or `ROADMAP.md` with context. Inline `TODO:` is a code smell here.
- **No global state.** Pass dependencies (DB connection, config, LLM client) explicitly. No module-level singletons.
- **Tests required for:** parsers (raw filing → structured section), the three-stage diff filter (especially Stage 1 rule-based logic), the anomaly score calculation, the eval grading logic.
- **Tests NOT required for:** trivial wrappers, pure config files, the LLM client wrapper itself (mock it), the Streamlit app surface.
- **Public API surface should be walkthrough-defensible.** Bar: walk an interviewer through any file, line by line, without flinching.

## §8 — How to work on tasks

### Adaptive turn size

Use small focused chunks when Ian is learning a new library, debugging, or thinking through a tradeoff, and larger integrated chunks when wiring known pieces together.

### Decision authority

- **Small calls (just make them, briefly note alternatives):** naming, internal module organization, log-message phrasing, function signatures, test names, helper utility extraction.
- **Ask first:** locked design changes, schema changes, eval harness changes, new dependencies, anything that touches the §4 push-back list.

### Severity-graded problem detection (mid-build)

When you notice something off while working:

- **Architectural concern** (current approach won't work, or breaks a §4 decision): stop and surface it before continuing.
- **Significant local concern** (current sub-task is fine but a related thing is wrong): finish the sub-task, then surface at end.
- **Small or future-only risk** (will matter later but not now): log briefly in `NOTES.md`, mention once, continue.

### Interview framing

Build the right engineering solution by default. The fact that this is a resume artifact is ambient context, not an active driver. Mention the interview angle only when a real engineering tradeoff materially affects the story (e.g. "the honest-framing decision in §4.7 means we explicitly avoid `signal` language in code identifiers").

## §9 — LLM usage conventions

The pipeline calls an LLM at five sites. Each has a **role** (cheap vs quality), a Pydantic-validated output schema, and a versioned prompt. `config/settings.toml` maps roles to models per provider; see `ARCHITECTURE.md` §9 for the active picks and Provider Fallover details.

| Call site | Where | Role | Output schema (Pydantic) | Prompt |
|---|---|---|---|---|
| `diff_gate` | Stage 2 of diff filter (`diff/gate.py`) | `cheap` | `DiffGateDecision` | `diff_gate_v1.txt` |
| `diff_summary` | Stage 3 of diff filter (`diff/summarize.py`) | `quality` | `DiffSummary` | `diff_summary_v1.txt` |
| `correlator` | Anomaly verdict synthesis (`correlator/analyzer.py`) | `quality` | `CorrelatorVerdict` | `correlator_v1.txt` |
| `guidance_extract` | 8-K guidance extraction (`valuation/guidance.py`) | `quality` | `GuidanceExtraction` | `guidance_extract_v1.txt` |
| `eval_judge` | LLM-as-judge fallback (`eval/grader.py`) | `quality` | `EvalJudgeVerdict` | inline `JUDGE_SYSTEM`, version `v1` |

See `ARCHITECTURE.md` §9 for the schemas and `ARCHITECTURE.md` §10 (`llm_call_log` table) for the persistence shape.

**Rules:**

- **Every LLM call is logged to SQLite** (`llm_call_log`: provider, model, prompt_version, tokens in/out, cost estimate, latency, call_site). Logging lives in the LLM client wrapper; bypassing it is a bug.
- **Every output is Pydantic-validated.** A parse failure IS a call failure — retry once with the same prompt, then mark the filing's pipeline stage as `*_failed` (see `ARCHITECTURE.md` §7).
- **Prompt templates are versioned.** Stored as `config/prompts/<name>_v<n>.txt` and selected by the call site's `PROMPT_VERSION`; `llm_call_log` records the version, so a prompt change is a version bump.
- **Spend is capped, not cached.** There is no LLM response cache: the status machine keeps finished filings from being re-sent, and `llm.max_spend_usd` in `config/settings.toml` stops calls once logged spend reaches it (`SpendCapExceeded`).
- **Role selection:** `cheap` for binary classification or extraction over many inputs (Haiku-grade); `quality` for synthesis, reasoning, or judgment (Sonnet-grade). Frontier-tier (Opus / gpt-4-class) only with explicit motivation.
- **Provider:** `config/settings.toml` sets the starting provider (OpenAI). On an `insufficient_quota` error the client falls over to Anthropic for the rest of that client instance (`ARCHITECTURE.md` §9 "Provider fallover").
- **Use prompt caching** when the same large context (e.g. the prior filing section) is reused across calls within a batch: pass it as `reusable_context`, which the client marks with Anthropic `cache_control` and places first for OpenAI's automatic prefix caching.

## §10 — File / directory layout

Subsystems live under `src/redline/`; tests are flat in `tests/` as `test_<module>.py`. Config is YAML for watchlist/events (versioned), TOML for runtime settings (stdlib `tomllib` parsed into Pydantic models), text for prompts.

```
config/          watchlist.yaml (8 tickers + CIKs, CIK authoritative), eval_events.yaml (locked events, each with locked_at),
                 settings.toml (thresholds, windows, cadence, weights, models, spend cap), prompts/<name>_v<n>.txt, valuation/*.yaml
src/redline/
  config.py      RedlineConfig (Pydantic + tomllib), YAML loaders
  poller.py      EDGAR polling loop
  fetcher.py     filing retrieval, caching, section parsing
  diff/          filter.py (Stage 1, rules), gate.py (Stage 2), summarize.py (Stage 3), analyzer.py (orchestrator)
  correlator/    signals.py (three anomaly signals), analyzer.py (orchestrator + LLM verdict)
  storage/       db.py (connections: WAL, query_only), schema.py (CREATE TABLE statements)
  llm/           client.py (provider wrapper: fallover, logging, spend cap), schemas.py, log.py
  eval/          harness.py, grader.py (binary + LLM-judge fallback), replay.py, report.py, models.py
  valuation/     xbrl.py, fcf.py, dcf.py, guidance.py, revalue.py, models.py, guidance_registration.py, *_eval.py
  dashboard/     app.py (disclosure monitor), valuation_app.py (DCF), data.py (queries), ui.py (charts)
scripts/         operational scripts: demo snapshots, backfills, eval report, screenshots, ui_check
spikes/          feasibility spikes, outside the package
data/            gitignored, except the committed demo snapshots demo.db and valuation_demo.db
```

## §11 — Current status

Status, milestones and history: `DECISIONS.md` (settled decisions, newest last), `ROADMAP.md` (phases), `EVAL.md` (scores). Test counts and spend are reported in the README; don't restate them here.

## §12 — Maintenance of this file

`CLAUDE.md` is for **structural and durable** session guidance. Transient stuff goes elsewhere:

- New runtime gotcha → `NOTES.md`
- Schema or subsystem design change → `ARCHITECTURE.md`
- New scope decision → `CLAUDE.md` §4 (only if it's a permanent direction-setter)
- Settled decision, milestone result or status change → a new numbered entry in `DECISIONS.md`
- New phase / milestone plan → `ROADMAP.md`
- Bug, surprise, learning → `NOTES.md`

Update rule: if the same thing is explained in two consecutive sessions, it belongs here. Otherwise, it doesn't.

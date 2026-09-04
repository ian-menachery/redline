# Redline

[![CI](https://github.com/ian-menachery/redline/actions/workflows/ci.yml/badge.svg)](https://github.com/ian-menachery/redline/actions/workflows/ci.yml) ![tests](https://img.shields.io/badge/tests-254%20passing-2c7a3f) ![coverage](https://img.shields.io/badge/coverage-%E2%89%A570%25-2c7a3f) ![python](https://img.shields.io/badge/python-3.11%2B-3776ab) ![ruff](https://img.shields.io/badge/lint-ruff-261230) ![mypy](https://img.shields.io/badge/types-mypy-2a6db2) ![llm](https://img.shields.io/badge/llm-OpenAI%20%2B%20Anthropic-1e3a5f) ![dashboard](https://img.shields.io/badge/dashboard-Streamlit-ff4b4b) ![license](https://img.shields.io/badge/license-MIT-lightgrey)

Every US public company files its annual report (a **10-K**), quarterly updates
(**10-Q**), notices of material events (**8-K**), and a **Form 4** each time an executive
trades their own stock — all into **EDGAR**, the SEC's public filing database. Those
documents are long, and each one is mostly copy-pasted from the one before it. The
interesting part is the fraction that *changed*: a risk factor that grew a new sentence, a
legal proceeding that turned specific, a liquidity discussion that started hedging.

**Redline reads the diffs so a human doesn't have to.** It watches eight companies on a
15-minute schedule, compares each new filing against that company's previous one, throws
away the cosmetic edits, and surfaces what actually changed — next to any insider trades
that landed in the same two-week window.

Two things make this harder than running `diff` on two text files, and handling them is
most of the engineering here:

- **Risk factors are sticky.** Companies re-file them near-verbatim year over year with
  minor counsel edits, so a naive diff returns almost pure noise. Redline runs a
  three-stage filter — deterministic normalization, then a cheap LLM gate, then a quality
  LLM summary — so the expensive model only ever sees candidates that survived the cheap
  checks.
- **Insider trades are mostly pre-scheduled.** Executives at large firms sell weekly under
  **10b5-1** plans arranged months ahead, which are uncorrelated with whatever was just
  filed *by design*. Redline excludes plan-driven trades before scoring anything — which is
  why it reports *fewer* anomalies than a tool that skips that step, and why one of its
  three graded events is a deliberate miss (see below).

It surfaces information; it does not tell anyone what to buy. No trade signals, no price
targets, and nothing described as "real-time" — EDGAR's fair-access policy caps how often
anyone may poll it, so "scheduled monitoring" is the honest description.

## The question, and what came back

> **Question.** Can a filing-diff pipeline surface the substantive disclosure changes a
> human analyst would flag, without drowning in the copy-paste that dominates these
> documents — and does joining insider trades to filing events add anything once
> pre-scheduled trades are excluded?
>
> **Graded how.** Against historical filing events pre-registered and locked *before* the
> system was pointed at them, each carrying a `locked_at` timestamp in
> [`config/eval_events.yaml`](config/eval_events.yaml). Fresh events go to a separate
> live-operation log and never enter the graded set, so cherry-picking is structurally
> prevented rather than promised.

**Answer: yes for disclosure diffing (2/2), no for insider correlation (0/1) — and the
"no" is the more useful half.** The correlator declined to flag the trades the criterion
expected, because every one of them was a pre-scheduled 10b5-1 sale. The criterion was
wrong, not the system; because it was locked first, that became a documented finding
instead of a quiet edit.

On the separately-locked 12-accession 8-K panel, revenue guidance — the only figure the
valuation model actually consumes — scored precision and recall of **1.000 / 1.000**.
Across *all* extracted metrics, including ones the pipeline never uses, raw precision was
**0.714**. Both numbers are published; the second is the one to quote when someone asks
what breaks.

Scorecard and the full reasoning on the miss are [below](#the-headline-result). The
generated report is [`EVAL.md`](EVAL.md).

**Status:** Phase 1 MVP complete, plus a shipped DCF valuation layer (Subsystem 7). **2/3** on the 3 of 12 pre-registered graded events (tag [`eval-pre-registration-v1`](https://github.com/ian-menachery/redline/releases/tag/eval-pre-registration-v1)); the 8-K guidance-extraction eval was separately expanded to a mechanically-selected, locked 12-accession panel (tag [`guidance-eval-registration-v1`](https://github.com/ian-menachery/redline/releases/tag/guidance-eval-registration-v1)). 254 tests passing (73% coverage, ≥70% CI-gated). Published results: [`EVAL.md`](EVAL.md). Total real LLM spend across the entire build: **$2.00** ($1.27 OpenAI + $0.73 Anthropic, under a $3 hard cap).

**Live demos:** [redline-edgar.streamlit.app](https://redline-edgar.streamlit.app/) (disclosure monitor) and [redline-valuations.streamlit.app](https://redline-valuations.streamlit.app/) (DCF valuation dashboard).

![Disclosure monitor — flagged filings, severity, and QoQ diffs](Screenshot.png)

<!-- Manual step: add a valuation-dashboard screenshot here. Capture the
     Valuations page of redline-valuations.streamlit.app (DCF range bar + FCF
     projection), save it as docs/valuation_dashboard.png, then add:
     ![Valuation dashboard — DCF range and FCF projection](docs/valuation_dashboard.png)
     Left as a comment (not a live image link) so the README has no broken image. -->


---

## At a glance

| | |
|---|---|
| Watchlist | PLTR · NET · SCHW · KEY · MRNA · VRTX · CVNA · ULTA (4 sectors; tickers and CIKs in [`config/watchlist.yaml`](config/watchlist.yaml)) |
| Filing types | 10-K · 10-Q · 8-K · Form 4 |
| Cadence | 15-minute polling, EDGAR fair-access compliant |
| LLM provider | OpenAI today (`gpt-4o-mini` cheap-role + `gpt-4o` quality-role), automatic fallover to Anthropic on `insufficient_quota` |
| Pipeline state machine | `fetched → parsed → analyzed → flagged` with retry queue (3 retries, 1-hour window) |
| Tests | 254 passing (73% coverage, ≥70% CI-gated) |
| Real LLM spend across the entire build | $2.00 ($1.27 OpenAI + $0.73 Anthropic) |

---

## What it is NOT

Locked decisions in [`CLAUDE.md`](CLAUDE.md) §4 after a critical review pass:

- **Not real-time.** EDGAR fair-access caps polling. Honest framing is "scheduled monitoring," 15-minute cadence.
- **Not a sentiment tool.** Sentiment on 10-Ks is weak signal and overdone in retail tooling.
- **Not an alpha generator.** No trade-signal generation. Information surfacing only.
- **Not a trading system.** No order placement, no portfolio management, no broker integration.
- **Not universe-wide.** Fixed 8 tickers across 4 sectors. Quality > coverage.

---

## The headline result

Eval scorecard against the 3 pre-registered events (the full set of 12 was scoped to 3 for Phase 1; the remaining 9 will live in a Phase 2 pre-registration tag):

```
global:        2/3
correlator     0/1
diff_analyzer  2/2

[PASS] cvna_10k_fy22       liquidity + ADESA acquisition surfaced at materiality 0.9
[PASS] key_10k_fy22        deposits + rate-environment shift surfaced at materiality 0.9
[FAIL] pltr_karp_form4_2024  documented pre-registration miss — see below
```

### The Karp miss: why the FAIL is a feature

The PLTR Karp 2024 event was supposed to test whether the correlator catches Alexander Karp's large open-market sales around Palantir's AIP product launch in November 2024. The `pass_criteria` required `"Karp" in correlator_payload.drivers`.

The correlator returned `anomalous=True` but the drivers list did **not** name Karp. Investigation:

1. All 24 of Karp's Form 4 transactions in Nov 2024 carry `is_10b5_1=1` (counted in the operational DB; the committed `data/demo.db` snapshot holds a 170-row subset of `form4_transactions`) — the footnote regex matched on every one of them (`"pursuant to a preexisting Rule 10b5-1 trading plan, entered into on December 12, 2023"`).
2. Per [`CLAUDE.md`](CLAUDE.md) §4.4 — a locked scoping decision after critical review — the correlator filters 10b5-1 plan-driven trades from the discretionary set. **The plan filter is non-optional.**
3. Karp's trades were correctly excluded as plan-driven. The correlator scored other insiders instead.
4. The eval criterion was written assuming Karp's sales were discretionary. **The criterion is inconsistent with the locked design.**

Per [`CLAUDE.md`](CLAUDE.md) §4.5: events stay locked, fresh events never substitute for failed events, misses get documented. The criterion stays; the FAIL stays. Full reasoning preserved in [`NOTES.md`](NOTES.md) §11.

This is the kind of finding pre-registration is for. Without it, a less-disciplined evaluation would have either:
- quietly swapped Karp out for a different test that would pass,
- removed the 10b5-1 filter to make the criterion satisfiable, or
- adjusted the criterion to match what the system produced.

All three would weaken the result. **2/3 with documented reasoning is stronger than 3/3 with hidden adjustments.**

---

## Architecture — five subsystems, status-driven pipeline

```mermaid
flowchart LR
    EDGAR[EDGAR<br/>fair-access API]
    POLL[Poller<br/>15-min cadence]
    FETCH[Fetcher<br/>+ cache]
    PARSE[Parser<br/>section extraction]
    DIFF[Diff Analyzer<br/>3-stage filter]
    CORR[Correlator<br/>Form 4 + ±14d]
    DB[(SQLite)]
    DASH[Streamlit Dashboard<br/>read-only]
    ALERT[Email/push alerts<br/>Phase 2]
    EVAL[Eval Harness<br/>3 of 12 registered]
    REPLAY[Replay Mode<br/>point-in-time]

    EDGAR --> POLL --> FETCH --> PARSE
    PARSE --> DIFF
    PARSE --> CORR
    DIFF --> DB
    CORR --> DB
    POLL --> DB
    FETCH --> DB
    DB --> DASH
    DB --> ALERT
    REPLAY --> PARSE
    EVAL --> REPLAY
    EVAL --> DB
```

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for the full SQLite schema and per-subsystem internals.

1. **EDGAR poller** ([`src/redline/poller.py`](src/redline/poller.py)) — 15-min cadence, watchlist-driven, last-seen accession cursor in SQLite. Fair-access compliant: ≤10 req/sec, descriptive User-Agent, exponential backoff. First-run logic seeds one filing per ticker so the dashboard has content immediately.

2. **Filing fetcher + parser** ([`src/redline/fetcher.py`](src/redline/fetcher.py)) — `edgartools`-backed. Extracts MD&A, Risk Factors, Legal Proceedings, and QDMR for 10-K/10-Q; per-item text for 8-K; structured transactions for Form 4. Idempotent re-parse for Form 4 cleanups. Retry queue: `fetch_failed` / `parse_failed` rows older than 1 hour get retried; 3 strikes → `failed_permanent`.

3. **Diff analyzer** ([`src/redline/diff/`](src/redline/diff/)) — three-stage filter (`ARCHITECTURE.md` §4):
   - **Stage 1** (deterministic, no LLM): canonical-token normalization (dates → `<DATE>`, currency → `<CURRENCY>`, percentages → `<PCT>`, large integers → `<INT>`) + paragraph-level diff + min-words filter (default 22). The normalization step eliminates the "headcount rolled, percentages refreshed, dates moved forward" class of noise before any LLM cost.
   - **Stage 2** (`cheap` role, `gpt-4o-mini`): binary "is this change substantive?" classifier with 6 few-shot anchors from manual diff calibration ([`config/prompts/diff_gate_v1.txt`](config/prompts/diff_gate_v1.txt)). Returns `DiffGateDecision { substantive, reason }`.
   - **Stage 3** (`quality` role, `gpt-4o`): structured summary with `change_type`, `materiality` (0–1), `summary`, `affected_topics`. Pydantic-validated output. Materiality ≥ 0.6 contributes to a `flagged_events` row.

4. **Insider-trading correlator** ([`src/redline/correlator/`](src/redline/correlator/)) — three signals (multi-insider cluster, per-insider volume z-score, per-insider direction flip) computed against `form4_transactions`, then synthesized into a `CorrelatorVerdict { anomalous, drivers, confidence }` by a quality-role LLM call. The locked 10b5-1 plan filter (which produced the Karp finding) is enforced here. Volume + direction signals abstain when an insider has fewer than 3 historical trades (per [`NOTES.md`](NOTES.md) §3.1 spike data); the LLM aggregates whatever signals are available.

5. **Streamlit dashboard** ([`src/redline/dashboard/app.py`](src/redline/dashboard/app.py)) — read-only against SQLite (`PRAGMA query_only=ON`, WAL mode handles concurrent reads + poller writes). Default view: last-N flagged events sorted by recency. Per-event expander surfaces filing metadata, diff summaries sorted by materiality, raw Stage-1 chunks (collapsed) with their Stage-2 gate decisions for auditability, correlator output with raw signals, and Form 4 transactions in window.

6. **DCF valuation layer** ([`src/redline/valuation/`](src/redline/valuation/), `ARCHITECTURE.md` §10) — event-driven revaluation from filing numbers, not sentiment (see [`CLAUDE.md`](CLAUDE.md) §4): XBRL companyfacts → reconstructed unlevered FCF → a range-based DCF engine (bear/base/bull + sensitivity), with an 8-K earnings-exhibit guidance extractor that maps a filed revenue-guidance figure into a year-1 growth input and logs an immutable before/after revaluation. A separate read-only recruiter dashboard ([`src/redline/dashboard/valuation_app.py`](src/redline/dashboard/valuation_app.py)) presents the two DCF-credible names (VRTX, ULTA) as ranges vs. a dated manual reference price; high-multiple/turnaround and financial-sector names are shown as monitored-not-valued. No buy/sell verdicts.

---

## LLM substrate — provider-agnostic with automatic fallover

Phase 1 starts on OpenAI to consume $4.98 of free credits, then falls over to Anthropic when those run out. The client ([`src/redline/llm/client.py`](src/redline/llm/client.py)) catches `openai.RateLimitError` / `BadRequestError` with an `insufficient_quota` signature, logs a `provider_switch` event to `llm_call_log`, flips a process-level `_active_provider` flag to `"anthropic"`, and retries the failed call. Subsequent calls in the same process skip OpenAI entirely.

Every LLM call is **Pydantic-validated** and **logged to SQLite** (`llm_call_log`: provider, model, prompt_version, tokens in/out, cost estimate, latency, cache_hit, status). No exceptions. Cost discipline lives here.

Schemas in [`src/redline/llm/schemas.py`](src/redline/llm/schemas.py): `DiffGateDecision`, `DiffSummary`, `CorrelatorVerdict`, `EvalJudgeVerdict`. All carry `extra="forbid"` for OpenAI structured-outputs compatibility.

---

## Eval harness — binary first, LLM judge fallback

Per [`ARCHITECTURE.md`](ARCHITECTURE.md) §11. Each event's `pass_criteria` is a Python-ish expression evaluated against a context built from the run's actual outputs:

```yaml
- id: key_10k_fy22
  ticker: KEY
  filing_type: 10-K
  period: FY2022
  tests:
    - diff_analyzer
  pass_criteria: >
    flagged_events.materiality_max >= 0.6
    AND any(t in diff_summary.affected_topics for t in [
      "available-for-sale", "afs", "deposits", "deposit_composition",
      "capital_ratio", "unrealized_losses"
    ])
  llm_judge_rubric: >
    A pass requires the diff analyzer to surface at least one of these
    FY2021 -> FY2022 disclosure shifts: large unrealized losses on
    available-for-sale (AFS) securities, deposit-composition or
    deposit-flight language, or capital-ratio sensitivity expansion.
  locked_at: 2026-05-11T17:30:00Z
```

The grader ([`src/redline/eval/grader.py`](src/redline/eval/grader.py)):
1. Normalizes YAML idioms (`AND`/`OR`/`NOT`/`true`/`false`/`null`) to Python keywords
2. Evaluates with controlled `eval()` in a single merged namespace (genexp scope fix included)
3. Returns `True` / `False` / `None`
4. On `None` (the criterion referenced a field that the run didn't produce), falls back to an LLM judge call using the event's `llm_judge_rubric` and `EvalJudgeVerdict` schema

---

## Design decisions worth defending

All locked in [`CLAUDE.md`](CLAUDE.md) §4. Each survived a critical review pass; each has a one-line "why."

1. **Drop sentiment as a headline feature.** Weak signal on 10-Ks; overdone in retail tools; easily dismissed at interview time. Lead with diff analysis.
2. **Diff analysis + insider correlation are the differentiators.** QoQ/YoY delta on MD&A, Risk Factors, Legal Proceedings, and QDMR with LLM summarization; Form 4 joined to filing events.
3. **Risk Factors are sticky.** Companies copy-paste them YoY with minor counsel edits. The noise filter is therefore first-class architecture, not an afterthought. The three-stage cascade exists precisely to suppress cosmetic boilerplate.
4. **Insider-trading correlator has a base-rate problem.** Most Form 4 activity is weekly 10b5-1 plan trades that are by-design uncorrelated with then-current filings. The correlator MUST distinguish plan-driven from discretionary trades or it produces visually impressive but meaningless output. *This is the locked decision that caused the Karp miss above — and validates the discipline.*
5. **Evals are non-negotiable and pre-registered.** 12 events drafted at Phase 0 with `locked_at` timestamps inside each entry. Cherry-picking structurally prevented.
6. **Small fixed watchlist (8 tickers, 4 sectors).** Quality of analysis > coverage.
7. **Honest framing.** Scheduled monitoring, not real-time. No alpha-generation claims.

---

## Tech stack

- **Python 3.11+** with modern type hints throughout
- **Pydantic v2** for all config and every LLM structured output (`RedlineConfig` parses `settings.toml` with stdlib `tomllib`; `.env` secrets via `python-dotenv`)
- **SQLite** — single source of truth (WAL mode; read-only dashboard connection)
- **`edgartools`** for EDGAR access
- **OpenAI SDK** + **Anthropic SDK** behind a provider-agnostic client with exception-driven fallover
- **Streamlit** for the dashboard
- **pytest** — 254 tests (73% coverage, ≥70% CI-gated) covering parsers, three-stage filter, anomaly signals, eval grader, LLM client, storage, the DCF valuation layer (DCF engine, FCF reconstruction, XBRL ingest, guidance extraction + its precision/recall grader, revaluation hook), and the dashboard chart builders

---

## How to run

```bash
# 1. Clone
git clone https://github.com/ian-menachery/redline.git
cd redline

# 2. Setup. requirements.txt is the only install command you need: it carries the
#    runtime pins AND an editable install of the package itself (`-e .`).
#    Do not run `pip install -e .` on its own — pyproject.toml declares no
#    runtime dependencies, so that yields a package that cannot import.
python -m venv .venv                 # `py -m venv .venv` if python isn't on PATH
.venv\Scripts\Activate.ps1           # Windows PowerShell
# .venv/Scripts/activate             # Windows Git Bash / cmd
# source .venv/bin/activate          # macOS / Linux
pip install -r requirements.txt

# 3. Set the EDGAR contact. SEC EDGAR fair access requires a genuine contact
#    address on every request; redline validates it at startup and raises rather
#    than send a placeholder, so this is not optional for any networked step.
#    A real address ships in config/settings.toml; override it with your own:
export REDLINE_EDGAR_UA="Redline (you@example.com)"     # $env:REDLINE_EDGAR_UA on PowerShell

# 4. Put OPENAI_API_KEY in .env (gitignored). Optionally ANTHROPIC_API_KEY for fallover.
#    Not needed for the dashboard or the test suite.

# 5. Poll EDGAR (first run seeds one filing per watchlist ticker)
python -m redline.poller --once

# 6. Parse the fetched filings
python -m redline.fetcher --once

# 7. Run diff analyzer (10-K/10-Q) and correlator (10-K/10-Q/8-K triggers)
python -m redline.diff.analyzer --once
python -m redline.correlator.analyzer --once

# 8. View results (works with no API key — reads the committed demo snapshot)
streamlit run src/redline/dashboard/app.py

# 9. Run the eval harness against pre-registered events
python -m redline.eval.harness --all
# or specific events:
python -m redline.eval.harness --event key_10k_fy22 --event cvna_10k_fy22

# 10. Continuous (local dev): poller + fetcher + analyzers in a loop
python -m redline.poller          # 15-min cadence
```

### Development

```bash
pip install ruff mypy pytest-cov   # dev tools, exactly what CI installs
ruff check .                       # lint
mypy src/redline                   # type-check
pytest -q                          # 254 tests, offline — no API key, no network
```

These three run on every push/PR via GitHub Actions ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)), matrixed over Python 3.11 and 3.12.

---

## What I learned

Five things that didn't show up in the planning docs but emerged during the build.

> **Provenance.** The figures in this section came from Phase 0.5 feasibility runs whose
> raw outputs (`spike/*.json`, `spike/*.log`) are gitignored, so they are **not
> reproducible from a clean clone** — read them as build notes, not verified results. The
> two committed artifacts behind item 1 are
> [`spike/pltr_10k_riskdiff.md`](spike/pltr_10k_riskdiff.md) and
> [`spike/pltr_10k_riskdiff_gated.md`](spike/pltr_10k_riskdiff_gated.md). The test and
> coverage counts above and everything in [`EVAL.md`](EVAL.md) are separate, and those
> *are* reproducible — see the commands in that file and under Cost transparency.

1. **Risk Factors stickiness is even higher than I assumed.** Two consecutive PLTR 10-Qs were ~99% identical at the paragraph level — only dates, dollar amounts, percentages, and headcount changed within otherwise identical sentences. The canonical-token normalization step was the right call, but its effectiveness varies sharply: it eliminated ~50 cosmetic-only diffs in 10-Q-vs-10-Q but only 3 of 117 in 10-K-vs-10-K. **10-K-vs-10-K is signal-dominated; 10-Q-vs-10-Q is noise-dominated.**

2. **The diff Stage 2 prompt over-flags.** My own first-pass scan of 17 PLTR FY22→FY23 chunks called ~29% substantive; the Stage 2 gate called 56%. The gate prompt needs further tightening (Phase 2). Documented in [`NOTES.md`](NOTES.md) §1.

3. **Form 4 `insider_name` includes issuer-name placeholders for some filings.** These polluted the correlator's discretionary set with $0.10/share "sales" that aren't real open-market transactions. Phase 2 work: LLM-based extractor will normalize.

4. **The 10b5-1 footnote regex hit-rate varies by issuer.** 73% for PLTR vs 48% for VRTX in the same 3-month window. The hit-rate alone isn't a reliable plan-vs-discretionary classifier — it depends on filer-template conventions. Treat the footnote scan as a signal, not a decision rule.

5. **Pre-registration discipline actually catches things.** The PLTR Karp miss above is the most informative single result in the entire eval, and it's only informative *because* the criterion was locked before the data was inspected.

---

## Cost transparency

| Phase / activity | LLM spend |
|---|---|
| Phase 0.5 Stage-2 dry-run on 85 chunks | $0.01 |
| Phase 1 entry smoke test | $0.001 |
| Phase 1 dry-run: PLTR Q1 2026 vs Q3 2025 diff | $0.75 |
| Phase 1 subsystem 4 dry-run | $0.00 (no Form 4 / trigger overlap) |
| Eval harness: PLTR Karp 2024 | $0.05 |
| Eval harness: KEY FY2022 10-K diff | ~$0.60 |
| Eval harness: CVNA FY2022 10-K diff | ~$0.60 |
| **OpenAI subtotal** | **$1.27 of $4.98 credits** |
| 8-K guidance extraction, 12-accession panel (Anthropic `claude-sonnet-4-6`, fallover) | $0.73 |
| **Total real LLM spend** | **$2.00** |

OpenAI credits carried the build to $1.27; when the OpenAI quota was exhausted,
the 8-K guidance extraction ran on the automatic Anthropic fallover ($0.73) — $2.00
total, under the $3 hard cap.

**What of this you can check.** The $1.27 OpenAI subtotal is reproducible from the
committed snapshot — 598 logged calls, all `provider='openai'`:

```bash
python -c "import sqlite3; print(sqlite3.connect('data/demo.db').execute(
  \"SELECT provider, COUNT(*), ROUND(SUM(cost_usd), 4) FROM llm_call_log GROUP BY provider\"
).fetchall())"
# -> [('openai', 598, 1.2741)]
```

The $0.73 Anthropic figure is **not** in any committed database. It lives in the
operational `data/redline.db`, which is gitignored, and the curated valuation
snapshot deliberately excludes `llm_call_log`. Take that row as reported, not
verified. The per-activity rows above come from the same operational DB; the two
marked `~` are rounded.

---

## Phase 2 directions

Listed in [`ROADMAP.md`](ROADMAP.md). Not pulled into Phase 1 because each is independent of the headline story:

- Tighten Stage 2 prompt based on observed over-flagging
- Form 4 LLM extractor for `plan_adopted_date` extraction + `insider_name` normalization
- Re-enable Stage 3 `reusable_context` once on a higher OpenAI TPM tier or post-Anthropic fallover (re-enables ~90% prompt-caching discount on the prior section across batched Stage 3 calls)
- Form 144 ingestion as a second correlator signal
- Live operation log infrastructure for "recent activity" demos, separate from the locked eval
- Anomaly-score combination formula committed (currently the LLM verdict aggregates the three raw signals; could replace with explicit weights once we have Phase 1 eval data)
- Email/push alerts for high-priority flags
- Hosting: both dashboards are live on Streamlit Community Cloud (read-only against committed curated snapshots); a VPS + scheduled-poller upgrade remains optional, not required
- 9 additional eval events with new `locked_at` timestamps in a `eval-pre-registration-v2` tag

---

## Project documents

| Doc | Purpose |
|---|---|
| [`docs/design.md`](docs/design.md) | **The "why"** — design decisions in narrative form (scope, the noise filter, the 10b5-1 correlator, DCF tool-choice, eval discipline, engineering guardrails). |
| [`docs/methodology.md`](docs/methodology.md) | **How a filing flows through the system** end-to-end, in plain terms. |
| [`EVAL.md`](EVAL.md) | Published, reproducible eval results (generated from `eval_runs`). |
| [`CLAUDE.md`](CLAUDE.md) | Operating manual for any working session in this repo. Locked scoping decisions (§4) + decision-authority rules (§8) + LLM usage conventions (§9). |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | System design reference. Subsystem internals, SQLite schema, LLM call boundaries, data-flow walkthrough, provider fallover. |
| [`NOTES.md`](NOTES.md) | Running notebook: `edgartools` quirks (§5), Form 4 + 10b5-1 details (§2-§3), PLTR Q2-vs-Q3 and FY22-vs-FY23 manual-diff verdicts (§1), Form 4 distribution spike (§3.1), eval findings (§11). |
| [`ROADMAP.md`](ROADMAP.md) | Phased plan: Phase 0 → 0.5 spike → 1 MVP → 2 hardening → 3 stretch → 4 explicit non-goals. |

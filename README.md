# Redline

**Reads SEC filings so you can see what changed.**

[![CI](https://github.com/ian-menachery/redline/actions/workflows/ci.yml/badge.svg)](https://github.com/ian-menachery/redline/actions/workflows/ci.yml) ![tests](https://img.shields.io/badge/tests-299%20passing-2c7a3f) ![coverage](https://img.shields.io/badge/coverage-%E2%89%A570%25-2c7a3f) ![license](https://img.shields.io/badge/license-MIT-lightgrey)

**Live demos:** [disclosure monitor](https://redline-edgar.streamlit.app/) · [DCF valuations](https://redline-valuations.streamlit.app/) (read-only, no login)

US public companies file an annual report (**10-K**), quarterly updates (**10-Q**) and notices
of material events (**8-K**) into **EDGAR**, the SEC's public database. Officers, directors and
large shareholders report their own trades on **Form 4**. The reports are long, and each one is
mostly copy-pasted from the one before it. The useful part is the fraction that *changed*.

**Redline watches eight companies, compares each new filing with that company's previous one,
throws away the cosmetic edits, and shows what is left.** It also sets insider trades from the
same two-week window next to the filing. The pipeline is built to run every 15 minutes; the
public demos serve a frozen snapshot of its output, dated on the page.

**A real finding.** Carvana's FY2022 10-K, compared with FY2021: the MD&A gained a section on
the ADESA acquisition, with wholesale vehicle sales up $689 million, and the interest-expense
and goodwill discussion changed. Redline rated these Major (materiality 0.9) and linked back to
the filing (screenshot below). The 0.9 is a model-assigned score for ranking, not a legal
materiality determination.

![The disclosure monitor: one finding expanded, showing what changed in the filing, its severity and topics, with a link to the source on EDGAR](docs/dashboard.png)

It surfaces information. It gives no trade signals or price targets, and it is not real-time.
The 15-minute interval is a design choice; EDGAR's own limit is 10 requests per second.
"Scheduled monitoring" is the accurate description.

## What the evidence supports

> **Question.** Can a filing-diff pipeline surface the changes a human analyst would flag,
> without drowning in copy-paste, and does adding insider trades help once pre-scheduled trades
> are set aside?
>
> **Graded how.** Against historical events chosen and locked *before* the system was run on
> them, each with a `locked_at` timestamp in [`config/eval_events.yaml`](config/eval_events.yaml).
> Fresh events go to a separate log and never enter the graded set. The lock is recorded in git
> (tag [`eval-pre-registration-v1`](https://github.com/ian-menachery/redline/releases/tag/eval-pre-registration-v1)),
> so it is checkable but self-attested.

```
global:        2/3
diff_analyzer  2/2   [PASS] cvna_10k_fy22   [PASS] key_10k_fy22
correlator     0/1   [FAIL] pltr_karp_form4_2024
```

All three were decided by the written pass criterion, not by the LLM-judge fallback
([`EVAL.md`](EVAL.md) lists the result for each).

**Limits, stated plainly.**
- Twelve events were drafted at the start; only three were graded in the end, and the other nine
  were deferred, not run. Three graded events is a small sample, and the two passes are well-known cases chosen with
  hindsight, graded by keyword criteria. They show the diff stage *can* find a major change.
  They do not measure its precision, and the Stage 2 gate over-flags (about 56% by the gate
  versus about 29% on a manual scan of one filing pair).
- The correlator has no passing graded event. The one it was graded on failed (below).
- On a separate locked panel of 12 8-K filings, revenue guidance, the only figure the valuation
  model uses, scored precision and recall of 1.000 / 1.000. That is 12 filings with hand-made
  labels. Across all extracted metrics raw precision was 0.714; both numbers are in
  [`EVAL.md`](EVAL.md).

### The Karp miss

The PLTR event asked whether the correlator would flag Alexander Karp's November 2024 sales as
anomalous, naming him as a driver. It didn't. Every one of those 24 Form 4 transactions carries
a 10b5-1 footnote (counted in the operational DB; `data/demo.db` holds a 170-row subset of
`form4_transactions`), and the correlator sets plan-driven trades aside by design. The locked
rubric itself describes the sales as plan-based and still expects them to be flagged for
concentration, which contradicts that design. The criterion was wrong, but it stays as written
and the FAIL stays. This also means the correlator has no validated evidence yet, and the
10b5-1 filter is a footnote-text heuristic (73% hit rate at PLTR, 48% at VRTX), not a legal
determination. It does not read the structured 10b5-1 checkbox that Form 4 has carried since
2023, and it does not extract the plan adoption date, which is what matters: a plan adopted
while holding material non-public information is the abuse the SEC's 2023 rules target. Full reasoning: [`NOTES.md`](NOTES.md) §3 and §11.

## How it works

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
    EVAL[Eval Harness<br/>3 of 12 registered]
    REPLAY[Replay Mode<br/>point-in-time]

    EDGAR --> POLL --> FETCH --> PARSE
    PARSE --> DB
    PARSE --> DIFF
    PARSE --> CORR
    DIFF --> DB
    CORR --> DB
    POLL --> DB
    FETCH --> DB
    DB --> DASH
    REPLAY --> PARSE
    EVAL --> REPLAY
    EVAL --> DB
```

Filings move through `fetched → parsed → analyzed`. A failure leaves the filing where it is and
retries on the next cycle, up to 3 times. Whether a filing is flagged is recorded in a
separate table. Full detail, including the SQLite schema, is in [`ARCHITECTURE.md`](ARCHITECTURE.md).

Two things make this harder than running `diff` on two documents:

- **Risk factors are sticky.** Companies re-file them near-verbatim, so a plain diff is almost
  all noise. Redline's three-stage filter ([`src/redline/diff/`](src/redline/diff/)) is:
  1. *Rules, no LLM:* normalize dates, currency, percentages and large numbers to tokens,
     diff paragraphs, drop short changes. Known limit: a change that only alters a number
(a margin going from 18% to 8%) normalizes to identical text and is dropped here.
  2. *Cheap LLM gate:* is this change substantive? (`gpt-4o-mini`, six few-shot anchors.)
  3. *Quality LLM summary:* change type, materiality 0–1, summary, topics (`gpt-4o`, validated
     against a Pydantic schema). Materiality ≥ 0.6 creates a flagged event.
- **Many insider trades are pre-scheduled.** Executives often sell under **10b5-1** plans set
  up months ahead, so those sales say little about a filing made later. The correlator
  ([`src/redline/correlator/`](src/redline/correlator/)) joins trades within ±14 days of the
  filing date (so it includes trades made after the filing, which a reader could not have
  seen on filing day), sets aside transactions whose footnotes indicate a plan, scores
  three signals on the rest (multi-insider cluster, per-insider volume, direction flip), and a
  quality-role LLM call returns a verdict with its drivers.

A **DCF valuation layer** ([`src/redline/valuation/`](src/redline/valuation/)) rebuilds
free cash flow from XBRL financials and runs a bear / base / bull range. A filed 8-K revenue
guidance figure can replace year-1 growth, and the before/after revaluation is logged. It values
only VRTX and ULTA. PLTR, NET, MRNA and CVNA are monitored, not valued: their cash flows
(high-growth or turnaround) do not anchor an FCF-based DCF. The two banks
(SCHW, KEY) are excluded because an unlevered-FCF DCF does not fit banks. The ranges depend on
stated assumptions (discount rate, growth path) in
[`config/valuation/`](config/valuation/); they are the author's inputs, not figures from a filing.

Every LLM call is validated against a Pydantic schema and logged to SQLite (provider, model,
prompt version, tokens, cost, latency). The client starts on OpenAI and falls over to
Anthropic for the rest of that client instance when OpenAI reports `insufficient_quota`
([`src/redline/llm/client.py`](src/redline/llm/client.py)). A hard spend cap stops calls at a
configured total. The `cache_hit` column records provider-side prompt caching; Redline keeps
no response cache of its own.

## The eval harness

Each event's pass criterion is an expression evaluated against that run's real outputs. If a
criterion references a field the run didn't produce, an LLM judge scores it against the event's
rubric instead.

```yaml
- id: key_10k_fy22
  ticker: KEY
  filing_type: 10-K
  period: FY2022
  tests: [diff_analyzer]
  pass_criteria: >
    flagged_events.materiality_max >= 0.6
    AND any(t in diff_summary.affected_topics for t in [
      "available-for-sale", "afs", "deposits", "deposit_composition",
      "capital_ratio", "unrealized_losses"
    ])
  locked_at: 2026-05-11T17:30:00Z
```

The grader ([`src/redline/eval/grader.py`](src/redline/eval/grader.py)) translates the YAML
idioms (`AND`, `OR`, `true`) to Python and evaluates the expression with `eval()` over a
fixed namespace. The criteria are locked, version-controlled files written by the repo owner,
not user input.

## Run it

```bash
git clone https://github.com/ian-menachery/redline.git
cd redline
python -m venv .venv
.venv\Scripts\Activate.ps1           # Windows PowerShell; macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt      # runtime pins plus an editable install of the package

# SEC fair access needs a real contact on every request, and Redline refuses to send a
# placeholder (example.com and friends are rejected). Set your own:
export REDLINE_EDGAR_UA="Redline (<your-email>)"       # $env:REDLINE_EDGAR_UA on PowerShell

# OPENAI_API_KEY in .env (gitignored); ANTHROPIC_API_KEY optional for fallover.
# Neither is needed for the dashboards or the tests.

python -m redline.poller --once              # poll EDGAR
python -m redline.fetcher --once             # fetch and parse filings
python -m redline.diff.analyzer --once       # diff 10-K/10-Q
python -m redline.correlator.analyzer --once # insider correlation
streamlit run src/redline/dashboard/app.py   # reads the committed demo snapshot, no key needed
python -m redline.eval.harness --all         # run the eval
```

Development checks, run on every push by [CI](.github/workflows/ci.yml) (Python 3.11 and 3.12):

```bash
pip install ruff mypy pytest-cov
ruff check .
mypy src/redline
pytest -q            # 299 tests, offline, no key; CI requires 70% coverage (currently 73%)
```

## Stack

Python 3.11+, Pydantic v2 (all config and every LLM output), SQLite (WAL, read-only dashboard
connection), `edgartools`, OpenAI and Anthropic SDKs, Streamlit, pytest. Watchlist: PLTR, NET,
SCHW, KEY, MRNA, VRTX, CVNA, ULTA ([`config/watchlist.yaml`](config/watchlist.yaml)).

## Scope, by design

Not real-time. Not a sentiment tool (weak signal on 10-Ks). Not an alpha generator or trading
system. Not universe-wide: eight tickers in four sectors, so each gets careful treatment. The
reasoning is in [`docs/design.md`](docs/design.md).

Total real LLM spend across the build was $2.00; the breakdown and what can be checked from the
repo are in [`docs/build-notes.md`](docs/build-notes.md).

## Documents

| Doc | Purpose |
|---|---|
| [`docs/design.md`](docs/design.md) | Design decisions in narrative form: scope, the noise filter, the 10b5-1 correlator, DCF choices, eval discipline. |
| [`docs/methodology.md`](docs/methodology.md) | How a filing flows through the system, in plain terms. |
| [`EVAL.md`](EVAL.md) | Eval results, generated from `eval_runs`. |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Subsystem internals, schema, LLM call boundaries. |
| [`docs/build-notes.md`](docs/build-notes.md) | What I learned, cost breakdown, directions not taken. |
| [`NOTES.md`](NOTES.md) | Running notebook: `edgartools` quirks, Form 4 and 10b5-1 details, manual-diff verdicts. |
| [`ROADMAP.md`](ROADMAP.md) | What is done, and what could come next. |

# Decisions

One entry per settled decision, numbered and chronological. Each entry states
what was decided, why, and **what it rules out**. The last field is the point:
it stops a future session from reopening the question. Never edit an entry in
place. A reversal is a **new** entry that supersedes an older one by number.

The locked scoping decisions stay in `CLAUDE.md` §4, which code and docs cite by
number. Entries 1-8 were backfilled on 2026-11-17 from `CLAUDE.md` §10-§11 and the
git history; dates are commit dates unless an entry says otherwise. Detail stays
where it already lives: `NOTES.md` for findings, `EVAL.md` for scores.

---

### 1. Phase 0: plan first, lock the scope (2026-05-11)

**Decided:** Four planning documents (`CLAUDE.md`, `ARCHITECTURE.md`, `NOTES.md`,
`ROADMAP.md`). The watchlist locked at 8 tickers in 4 sectors. The eval set drafted
with subsystem tags and pass criteria. The scoping decisions in `CLAUDE.md` §4
locked after a critical review pass. A `src/redline/` package with one directory
per subsystem.

**Why:** The scope decisions are what the project defends in interviews, so they
were settled before any code. One directory per subsystem because five subsystems
will grow.

**Rules out:** A flat source layout. A separate `signals/` directory under
`correlator/`: premature with three signals (deferred, not rejected). Relitigating
§4 without a new entry here.

---

### 2. Phase 0.5: the Day 0 spike, then pre-registration (2026-05-11)

**Decided:** `edgartools` verified across 10-Q, 10-K, 8-K and Form 4. Risk Factors
stickiness validated by hand-diff (`NOTES.md` §1). Form 4 distribution spike done
(`NOTES.md` §3.1). The Stage 2 dry-run gated 85 chunks. The eval set was
pre-registered, 3 of a planned 12 events, and tag `eval-pre-registration-v1` pushed.

**Why:** Prove the data source and the noise problem before building on them; lock
the graded events before seeing any system output (§4.5).

**Rules out:** Changing a registered event or its pass criterion after the tag.

---

### 3. A provider-agnostic LLM client that starts on OpenAI (2026-05-11)

**Decided:** One client for every LLM call. Phase 1 starts on OpenAI
(`gpt-4o-mini` cheap role, `gpt-4o` quality role) and falls over to Anthropic
(`claude-haiku-4-5`, `claude-sonnet-4-6`) on an `insufficient_quota` error.
Selection logic in `src/redline/llm/client.py`, role-to-model mapping in
`config/settings.toml`, rationale in `ARCHITECTURE.md` §9.

**Why:** To consume $4.98 of existing OpenAI credits before paying for Anthropic.

**Rules out:** Call sites that pick a provider or model themselves. Module-level
provider state (§7).

---

### 4. Phase 1 MVP complete: 2/3 on the pre-registered events (2026-05-12)

**Decided:** All five subsystems shipped: poller, fetcher + parser, three-stage diff
analyzer, correlator, Streamlit dashboard. The LLM substrate is provider-agnostic
with automatic Anthropic fallover. Replay + eval harness scored 2/3 on the 3
pre-registered events: KEY and CVNA pass; PLTR Karp is a documented FAIL. 112 tests
passing. Total OpenAI spend $1.27.

**Why:** The Karp miss stays a miss: it is informative only because the criterion
was locked before the data was inspected (`NOTES.md` §11).

**Rules out:** Swapping the Karp criterion or event to turn the FAIL into a pass
(§4.5).

---

### 5. A DCF valuation layer driven by filed numbers (built 2026-07-27, assumptions verified 2026-07-28)

**Decided:** Subsystem 7: event-driven revaluation from XBRL financials. The Phase 0
gate (`spikes/valuation_feasibility.py`, `NOTES.md` §6) found (a) the XBRL spine
is clean for all 8 names via `Company.get_facts()` / `get_financials()`, and (b)
forward guidance is not in the 10-K/10-Q MD&A that redline diffs; it lives in 8-K
earnings exhibits, so narrative extraction moved to a separately gated 8-K
follow-on (entry 6). Shipped: `dcf.py` (bear/base/bull ranges + sensitivity),
`xbrl.py` (companyfacts ingest), `fcf.py` + `models.py` (base builder, assumptions,
validation), `revalue.py` (immutable before/after hook), `validation_eval.py`
(FCF-base eval), `config/valuation/{assumptions,fcf_mapping_v1}.yaml` and a
dashboard valuation section. Ian verified the assumptions (transcribed
2026-07-28): all six names are `is_placeholder: false`, with WACC, terminal growth
and reference price sourced offline. An `ILLUSTRATIVE — NOT VALIDATED` banner fires
on any card whose assumptions are reset to placeholder. Validation: edgartools FCF
and an independent DB reconstruction agree to 0.00%.

**Why:** Revaluation from filing numbers adds analysis without sentiment or alpha
claims (§4).

**Rules out:** A DCF for the banks (SCHW, KEY): unlevered-FCF DCF is wrong for
financials. Showing placeholder assumptions without the banner.

---

### 6. The 8-K guidance hook, scored on a locked 12-accession panel (built 2026-07-27, run live 2026-07-30)

**Decided:** The feasibility gate passed: 0.80 of item-2.02 8-Ks carry extractable
guidance in the EX-99.1 earnings exhibit. `valuation/guidance.py` extracts typed
figures into `extracted_figures` (confidence-gated, with raised / lowered /
reaffirmed deltas); `revalue.run_guidance_revaluations` lets a filed
revenue-guidance figure override year-1 growth as a before/after link with
source `guidance`; `guidance_eval.py` grades precision and recall. It ran live on
`claude-sonnet-4-6` through the Anthropic fallover, on a panel expanded to a
mechanically selected, locked 12-accession set (tag
`guidance-eval-registration-v1`). See `NOTES.md` §7 and §12, and `EVAL.md`.

**Why:** Guidance is where the forward-looking signal actually lives (entry 5).
`EVAL.md` leads with the pipeline-faithful number: revenue guidance, the only DCF
input, at trigger-eligible precision/recall 1.000/1.000. The raw all-metrics score,
0.714, is reported beside it as the honest held-out gap.

**Rules out:** Choosing panel accessions by hand. Reporting the 1.000 without the 0.714.

---

### 7. Public demos on Streamlit Community Cloud (by 2026-07-29)

**Decided:** Two read-only dashboards, the disclosure monitor and the DCF
valuations app, run on Streamlit Community Cloud from committed snapshots
(`data/demo.db`, `data/valuation_demo.db`, kept in git through `.gitignore`
exceptions). The poller still runs locally against `data/redline.db`.

**Why:** Recruiters can see the system without a key or a local install.

**Rules out:** The Phase 0 plan line "local first; VPS / Streamlit Cloud only if the
project earns it" (superseded). Writes from a hosted dashboard.

---

### 8. Status at the last CLAUDE.md refresh (working copy of 2026-09-17)

**Decided:** Phase 1 and the DCF layer complete; 298 tests across the project;
Phase 2 (Hardening) next, per `ROADMAP.md` Phase 2.

**Why:** Recorded so the numbers have a date; `README.md` carries the current counts.

**Rules out:** Nothing; it is a status snapshot.

---

### 9. CLAUDE.md holds rules; status and history live here (2026-11-17)

**Decided:** `CLAUDE.md` §11 became a pointer to this file. §10 now shows the built
layout instead of the Phase 0 proposal, which differed: parsing lives in
`fetcher.py`; there is no `pipeline.py` or `storage/models.py`; `correlator/form4.py`
and `anomaly.py` became `analyzer.py` and `signals.py`; `eval/grading.py` became
`grader.py`; the judge prompt is inline in `grader.py` rather than
`config/prompts/judge_v1.txt`; tests are per module rather than the four planned
files. §9 no longer describes an LLM response cache keyed on
`(prompt_version, provider, model, content_hash)`: it was planned in Phase 0 and
never built.

**Why:** `CLAUDE.md` loads in every session, so it should state what is true now.

**Rules out:** Status logs, test counts and phase narratives in `CLAUDE.md`.

---

### 10. Final polish pass and freeze (2026-12-06)

**Decided:** One bounded pass before the project is parked until Aug 2027. Five
reviewer personas (recruiter, hiring manager, senior engineer, SEC skeptic, designer)
read the repo and the demos; their findings were merged into one ranked list. Applied:
a shorter README that states the eval's limits, a not-advice line and neutral
"unusual insider activity" wording on both dashboards, CSS and chart fixes, re-shot
screenshots, and removal of `STATE.md` and `AGENT_BRIEF.md` from the public tree. Two
review bugs were fixed first: the correlator sweep could mark a 10-K/10-Q `analyzed`
before the diff ran, and model-written topics were not HTML-escaped. The remaining ideas
are ordered in `ROADMAP.md` under "Status: frozen".

**Why:** The review's main finding was that the diff stage, the headline claim, has no
measured precision; the README now says so rather than leaving it to a reader to notice.

**Rules out:** New graded eval events (the lock stands), changing DCF assumptions, and
any further work before the Aug 2027 review unless the owner reopens it.

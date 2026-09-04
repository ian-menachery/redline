# STATE

## Phase
Active phase: **1 (redline)**. Phase 2 = pmra, Phase 3 = dealflow (README/docs only).
crosswalk is excluded from all phases (AGENT_BRIEF.md §1).

## Scores

Measured 2026-09-04 by running the §5 gate, not by reading code.

| Repo | Clarity | Clean-clone | Live proof | Claim integrity | Finding | Total |
|---|---|---|---|---|---|---|
| redline | 2 | 2 | 2 | 2 | 2 | **10**/10 |
| pmra | 2 | 1 | 2 | 2 | 2 | **9**/10 *(survey-derived, gate not yet run — runs at Phase 2 activation)* |
| dealflow | 1 | 0 | 0 | 0 | 0 | **1**/10 *(survey-derived; Phase 3 scores README clarity + finding only)* |

**redline gate output, 2026-09-04** — fresh venv at `C:\Users\ianme\AppData\Local\Temp\rlv`
(short path required; the session scratchpad path exceeds Windows' 260-char limit and
`pip install streamlit` fails there on its bundled template assets):

```
py -m venv <venv>
<venv>\Scripts\python -m pip install -r requirements.txt -q     # clean, all imports OK
<venv>\Scripts\python -m pytest -q                              # 254 passed in 17.95s
<venv>\Scripts\python -m pytest -q --cov=redline --cov-report=term   # TOTAL 73%
<venv>\Scripts\python -m ruff check .                           # All checks passed!
git ls-files '*.py' | xargs wc -l | tail -1                     # 15357 total (85 files, post-commit)
py scripts/ui_check.py                                          # 2 findings, both §9 design work
```

**Claim-integrity reproduction commands, run 2026-09-04:**

| README claim | Command | Result |
|---|---|---|
| 254 tests passing | `pytest -q` | `254 passed` |
| 73% coverage, ≥70% CI-gated | `pytest -q --cov=redline --cov-report=term` | `TOTAL 73%` |
| ruff clean | `ruff check .` | `All checks passed!` |
| $1.27 OpenAI spend | `sqlite3 data/demo.db "SELECT provider,COUNT(*),ROUND(SUM(cost_usd),4) FROM llm_call_log GROUP BY provider"` | `('openai', 598, 1.2741)` |
| 2/3 graded events | `sqlite3 data/demo.db "SELECT event_id,graded_pass FROM eval_runs"` | 4 rows, matches EVAL.md:16-18 |
| all 13 GitHub/shields URLs | `curl -o /dev/null -w '%{http_code}'` | 200 (clone URL 301, expected) |
| both Streamlit demo URLs | same | **303** — free-tier apps asleep since the 2026-08-01 push |

**Claim integrity scored 2 under a stated interpretation.** The rubric's literal bar is
"every number reproduced by a command run today." Some README figures cannot be: the five
"What I learned" statistics derive from `spike/*.json` / `spike/*.log`, which `.gitignore`
excludes by design, and the $0.73 Anthropic subtotal lives only in the gitignored
operational DB. Rather than delete honest content or un-ignore the spike outputs, each is
now **explicitly labelled non-reproducible with its source**. Reaching a literal 2 would
require committing the spike artifacts — an owner decision, logged under Blocked.

## Completed

- [2026-09-04] redline: **claim integrity** — branch `pass/redline-claim-integrity`.
  §5.1 mandatory fixes (EDGAR contact) plus 10 further defects. Verified: 254 passed,
  73% coverage, ruff clean, 13/13 non-Streamlit URLs 200.
  Commits (oldest first): `082be9f`, `a9a3f56`, `264738f`. `master` untouched at `6345ae9`.
  - §5.1: non-owner contact purged from **13 tracked files** (`ARCHITECTURE.md`,
    `NOTES.md`, `config/settings.toml`, 10 × `spike/*.py`); `config/settings.toml`
    now ships `Redline (ianmenachery@gmail.com)`; loader resolves `REDLINE_EDGAR_UA`
    over the settings value and raises `RuntimeError` if the resolved string lacks
    `"@"`; `scripts/ui_check.py` created with both address patterns permanent;
    `REDLINE_EDGAR_UA` documented in the README install section. 8 new tests in
    `tests/test_config.py`, including that a placeholder env var cannot bypass the guard.
  - `CLAUDE.md` matched the grep on "Northeastern" — the university in §2, biographical,
    not a contact. Correctly left unchanged.
  - MIT `LICENSE` added; the badge had claimed it with no file present.
  - `pydantic-settings` claim corrected in 5 files (README, CLAUDE.md ×3, ARCHITECTURE.md
    ×2, ROADMAP.md) — never imported; `config.py` uses `pydantic.BaseModel` + `tomllib`.
  - Test count 246 → 254 in 6 places; coverage stated as measured 73%.
  - `guidance-eval-registration-v1` link href fixed (was the bare repo root; the tag
    exists and now returns 200).
  - Event id `pltr_karp_form4_24` → `pltr_karp_form4_2024` (the old id fails `--event`).
  - Mermaid "Eval Harness / 12 events" → "3 of 12 registered".
  - Install path: `git clone` step added, all three activate forms, `requirements.txt`
    as the only install command; the `pip install -e ".[dev]"` instruction removed.
  - `requirements.txt` stale "Graduate to pyproject.toml at Phase 1 start" header
    rewritten; `.coverage` added to `.gitignore`; `NOTES.md` §13 records both open items.

## Blocked

- [2026-09-04] redline: **`edgartools>=3.0` is unpinned and a fresh install now fails
  `mypy`.** A clean venv resolves 5.56.0; the repo `.venv` has 5.31.0. `mypy src/redline`
  is clean on 5.31.0 and reports 5 errors on 5.56.0 (`xbrl.py:146` union-attr;
  `replay.py:51,80,130,134` name-defined). Neither file was edited — pure upstream drift.
  Guardrail 2 forbids adding a pin or an upper bound, so this needs an owner decision.
  The README's mypy badge is version-dependent until then. Recorded in `NOTES.md` §13.
- [2026-09-04] redline: **`pyproject.toml` has no `[project.dependencies]`.** Guardrail 2
  puts relocating the pins out of scope even though it is not a version change. The README
  now documents the working path instead. Recorded in `NOTES.md` §13.
- [2026-09-04] redline: **both hosted demo URLs return 303, not 200.** Streamlit Community
  Cloud free tier sleeps after ~7 days idle and the last `master` push was 2026-08-01. A
  `pass/*` branch cannot fix this — Cloud only rebuilds on a push to `master`, and waking a
  sleeping app needs a human click. Live proof currently scores 2 only via the rubric's
  committed-screenshot clause.
- [2026-09-04] redline: **`MAX_EXPANDERS_PER_APP` in `scripts/ui_check.py` is unset.**
  Guardrail 8 forbids the agent inventing a taste threshold. `app.py` has 4 expander sites,
  `valuation_app.py` has 1. The check prints both counts and does not gate until a number
  is set.
- [2026-09-04] redline: **committing the `spike/*.json` evidence** would make the five
  "What I learned" statistics literally reproducible. `.gitignore:38-39` excludes them
  deliberately. Owner decision.
- [2026-09-04] dealflow: **no git remote and a dirty working tree** (11 modified tracked
  files + untracked `LICENSE`). Declared an owner decision by AGENT_BRIEF.md §1; nothing
  attempted.

## Do not retry

- *(empty)*

---

## Session 1 close-out (2026-09-04)

**Phase 1 target met: redline 9/10.** Live proof is the one dimension that did not
reach 2, and it regressed from 2 to 1 *because of* this session's design work — see
Blocked. Phase 2 (pmra) is not started.

Iterations used: 7 of 12. Branches are **stacked**, not independent, because every
README dimension touches the same first screen and independent branches off `master`
would conflict:

```
master 6345ae9
 └─ pass/redline-claim-integrity   082be9f, a9a3f56, 264738f, +STATE
     └─ pass/redline-clarity        480bc8c
         └─ pass/redline-finding    9769d3c
             └─ pass/redline-design-tokens      949cbf1
                 └─ pass/redline-design-valuation   9bb1506
                     └─ pass/redline-design-app        acefb40
```

Review the tip (`pass/redline-design-app`) to see everything, or each branch in turn
for one dimension at a time. Nothing is pushed; `master` is untouched at `6345ae9`.

### Completed, continued

- [2026-09-04] redline: **clarity** 1 → 2, branch `pass/redline-clarity`, `480bc8c`.
  The opening required seven unglossed domain terms before the first period. Rewritten
  to define each filing type in passing and state the premise, then name the two
  problems that make this harder than `diff`. 254 passed, ruff clean.
- [2026-09-04] redline: **finding** 1 → 2, branch `pass/redline-finding`, `9769d3c`.
  Added a question-and-answer block at README line 35, ~220 lines above install. States
  the falsifiable question, how grading is locked, and the answer split by subsystem.
  The correlator's 0/1 leads as the more useful half. Both guidance numbers appear
  together (1.000/1.000 on revenue, 0.714 raw) rather than only the flattering one.
- [2026-09-04] redline: **section 9 design pass**, 3 commits, all `ui_check` clean.
  `949cbf1` tokens: palette 11 scattered hex values → 6 named constants, Public Sans +
  IBM Plex Mono with tabular figures, gridlines → single baseline rule, all
  `cornerRadius` dropped, 1080px content measure.
  `9bb1506` valuation app: both metric rows and all three bordered containers removed,
  `st.columns([3, 2])` collapsed to single column, 5 in-plot chart titles → text headings.
  `acefb40` disclosure monitor: `st.columns([3, 1])` reading column + Flags margin rail,
  3-metric hero row removed, finding cards de-bordered, both inline `style="color:#..."`
  spans replaced with a shared `.dim` class, last 3 chart titles moved out,
  `_pipeline_counts()` extracted so hero prose and funnel share one set of queries.
  Verified with `streamlit.testing.v1.AppTest`: both apps execute clean with **zero**
  `st.metric` elements remaining. Neither app now contains a hex value.

### Blocked, continued

- [2026-09-04] redline: **`Screenshot.png` is now stale and Live proof dropped 2 → 1.**
  It depicts the pre-redesign navy UI, so the README's only visual proof no longer
  matches the shipped app. Both hosted URLs still return 303. **This needs Ian's hands**
  — see Do not retry. Until a fresh capture lands, the README shows a design that no
  longer exists, which is a claim-integrity problem as much as a Live-proof one.
- [2026-09-04] redline: **`use_container_width` is past its removal date.** Streamlit
  emits "will be removed after 2025-12-31" on ~15 call sites across both dashboards;
  today is 2026-09-04, so it survives on warning only. If Streamlit Cloud upgrades, both
  hosted apps break. Migrating to `width='stretch'` touches every chart and dataframe
  call — a behaviour change across the render surface, so it needs an owner decision
  rather than being folded into a design commit.
- [2026-09-04] redline: **two section 9 interpretations need review.** (a) "One hue per
  chart" cannot separate 2 series in `fcf_projection`/`ev_split` or 3 in
  `form4_timeline`; read as one hue per *series role*, ledger/graphite/redline only.
  This displaced an Okabe-Ito palette chosen for colorblind safety — the replacements
  separate on lightness as well as hue, so CVD legibility should not regress, but that
  is reasoning, not a measurement. (b) Legends kept on those three charts, unboxed and
  top-anchored; section 9 bans boxed legends and direct-labelling grouped bars is
  fragile.

### Do not retry

- [2026-09-04] **Headless-Chrome screenshot capture of the Streamlit dashboards.**
  Two attempts, both produced unhydrated frames; Chrome's `--screenshot` fires on the
  load event and `--virtual-time-budget` advances virtual time past the websocket
  handshake Streamlit needs to render.
  - Attempt 1: `--virtual-time-budget=25000` → dark skeleton placeholder (17 KB).
  - Attempt 2: `--virtual-time-budget=90000 --run-all-compositor-stages-before-draw
    --force-prefers-color-scheme=light --disable-background-timer-throttling`, apps
    pre-warmed with a `?embed=true` request first → blank frame (13.5 KB). The frame
    *was* `#F7F8F7` paper, which at least confirms the new theme applies.
  Playwright would solve this and guardrail 2 forbids installing it. **Ian should capture
  both dashboards by hand** (`streamlit run src/redline/dashboard/app.py`, and the
  valuation app) and save them as `Screenshot.png` and `docs/valuation_dashboard.png`;
  the second path is already named in the `README.md` TODO comment that is still open.

### Blocked, addendum

- [2026-09-04] redline: **`db.connect(read_only=True)` is not read-only at the file
  level.** `src/redline/storage/db.py` sets `PRAGMA query_only=ON`, which blocks writes
  via SQL but does not stop SQLite from writing to the file itself. Running either
  dashboard locally dirtied the committed `data/valuation_demo.db` (same 176128 bytes,
  internal page churn), which `git status` then reports as a modified tracked file — one
  careless `git add` from committing snapshot churn. The fix is opening with the URI form
  `sqlite3.connect("file:...?mode=ro", uri=True)`. It only affects the two dashboard
  callers, but it changes connection behaviour in a module every subsystem imports, so it
  wants an owner decision rather than being folded into a design commit. Harmless on
  Streamlit Cloud (ephemeral filesystem); locally it means a dashboard run leaves the
  working tree dirty.

### Resolved (2026-09-04, session 2)

- **Section 9 interpretation (a), the "one hue per chart" reading, is resolved and no
  longer Blocked.** The owner amended the rule: one hue for single-series charts and
  continuous encodings, Okabe-Ito in fixed order for categorical series, redline reserved
  for flagged points in both cases, legends unboxed. `AGENT_BRIEF.md` section 9 now says
  this. Okabe-Ito is restored in `fcf_projection`, `ev_split` and `form4_timeline`, and
  `scripts/ui_check.py` gained a `PALETTE` constant (7 interface values + 8 Okabe-Ito)
  plus `check_palette()`, which fails on any hex literal in the dashboard package or
  `.streamlit/config.toml` outside that set.

  Note: the entry was recorded under **Blocked**, not **Do not retry** — the instruction
  to remove it from Do-not-retry found nothing there. Do-not-retry held only the
  headless-Chrome screenshot item, which session 2 addresses separately.

  Side effect worth stating: `REDLINE` is now referenced by no chart at all. It is used
  only by the `severity-major` CSS rule. That is correct under the amended rule — none of
  these charts plots a flagged point — but it means the reserved-for-flags hue is
  currently unexercised in chart code.

### Session 2 (2026-09-04)

- [2026-09-04] redline: **`use_container_width` migrated**, branch
  `pass/redline-width-param`. 11 sites, all `=True` → `width="stretch"`
  (app.py 4: altair_chart ×3, dataframe ×1; valuation_app.py 7: altair_chart ×6,
  dataframe ×1). Converted by resolving each site's enclosing element, not by sed:
  Streamlit 1.63.0 gates `"content"` behind `validate_width(..., allow_content=True)`,
  which `st.altair_chart` and `st.dataframe` pass but `st.container`
  (`WidthWithoutContent`) does not. No site existed where neither replacement was
  valid. Verified by running both apps as real servers — zero deprecation lines in
  either stdout log, where the previous run emitted them per chart.
- [2026-09-04] redline: **Okabe-Ito restored**, branch `pass/redline-okabe-ito`.
  See Resolved above. `PALETTE` + `check_palette()` added to `scripts/ui_check.py` and
  proven non-vacuous (injecting `#DDE1E1` for `#DDE1E0` is caught).
- [2026-09-04] redline: **live proof 1 → 2**, branch `pass/redline-screenshots`.
  `docs/dashboard.png` and `docs/valuation_dashboard.png` captured from the redesigned
  apps and committed; the stale pre-redesign `Screenshot.png` is deleted along with
  every reference, and the open README screenshot TODO is closed. The disclosure image
  sits above the description, the valuation image below the live-demo links.
  Capture details: `?embed=true` **was** used — it strips the toolbar and footer without
  altering the 1080px content measure or the `[3, 1]` column split, both verified in the
  DOM (`.block-container` width 1080; columns 682px / 222px). Content selectors:
  `span.severity-pill` for app.py (severity annotations only exist once findings render)
  and `[data-testid="stVegaLiteChart"]` for valuation_app.py. Both passed the
  blank-detection gate on the first attempt — stddev 28.7 / 45.2 against a floor of 12,
  and 814 / 3784 distinct colours against a floor of 50.

### Resolved, session 2

- **Headless-Chrome screenshot capture is no longer Do-not-retry.** The owner granted a
  narrowly-scoped guardrail 2 exception: Playwright + Pillow in an isolated venv at
  `.tools/shot`, gitignored, absent from `requirements.txt` and `pyproject.toml`, and
  imported by nothing the package or tests touch. The original diagnosis held — waiting
  on a rendered element instead of the load event is what fixed it. `networkidle` would
  never have worked either, since Streamlit holds a persistent websocket.
  `scripts/shoot.py` now does the capture and refuses to publish a frame that fails the
  content gate.

### Blocked, session 2

- [2026-09-04] redline: **`watchlist_by_sector` has a nonsensical axis and conveys
  nothing.** It is the primary chart in the committed valuation screenshot, and its
  x-axis runs `0.0 0.1 0.2 … 2.0` — fractional tick labels for a count of companies.
  All four sectors hold exactly 2 companies, so all four bars are identical full-width
  bars. Pre-existing (`count():Q` on a continuous scale), not introduced by the design
  work, and deliberately not folded into the screenshot commit. The axis needs
  `tickMinStep=1` / integer format at minimum; whether a 4×2 breakdown deserves a chart
  at all is a design call.
- [2026-09-04] redline: **a tall Streamlit column silently drops its sibling's
  content.** Filling the wide reading column before the margin rail made the rail render
  as a correctly-sized 222px box with empty `innerText` — the Flags heading was in the
  element tree per `AppTest` but absent from the DOM. Filling the short column first
  fixes it, and that is what `app.py` now does with the reason recorded inline. This is
  the same family as the existing sidebar-ordering workaround. Worth watching on a
  Streamlit upgrade; `AppTest` does **not** catch it, so only a DOM check would.

### Owner decision: git history retains the third-party address (2026-09-04)

**Recorded late.** Section 5.1.4 required this under Blocked after session 1 and it was
not written here — it was only reported in chat and in `a9a3f56`'s commit body. A fresh
session reading STATE.md would have missed it. Corrected now, with the decision.

`git log --all -S "[redacted non-owner address]" --oneline` returns 8 commits. Five are Phase 0.5 and
contain the address in file contents:

```
44f435e  Phase 1 entry: LLM substrate + provider-agnostic client
d057915  Phase 0.5 sitting 2 part 2: form4 distribution + Stage 2 dryrun
4f5616b  Phase 0.5 sitting 2 checkpoint: 10-K spike + Stage 1 redesign
2721135  Phase 0.5 sitting 1: edgartools spike + findings
e8a3733  Initialize redline: Phase 0 planning docs
```

The other three (`082be9f`, `a9a3f56`, `264738f`) are session 1's own commits, which quote
the address while documenting its removal.

**Decision: leave history alone.** Do not rewrite. Do not force-push. The working tree is
already clean — 13 files purged, `scripts/ui_check.py` enforcing both address patterns
permanently — and the address was a genuine contact at the time it was committed.

Reasons a rewrite was rejected, so this is not reopened:

1. **It would break the eval's tamper-evidence.** Rewriting changes every sha, including
   the commits behind four annotated tags. `eval-pre-registration-v1` (`652fa8e`) and
   `guidance-eval-registration-v1` (`a125d51`) are load-bearing; the latter's own message
   describes itself as "the tamper-evident proof that the selection rule and panel were
   fixed BEFORE any figures were extracted or scored." That tag's position in immutable
   history *is* the pre-registration argument the README leads with, and both tag URLs
   currently return 200 on GitHub.
2. **Publishing it needs a force push**, which guardrail 5 forbids. Until pushed, local
   and public tags disagree.
3. **The proposed replacement was itself banned.** The rewrite as first specified targeted
   `[redacted non-owner address]`, which matches `ui_check.py`'s own non-owner-address
   FORBIDDEN pattern and contradicts section 5.1.1 ("`ianmenachery@gmail.com` is the only
   contact permitted anywhere in the repo"). It would have reintroduced a banned address
   into all of history and failed the standing check.
4. **It would falsify the record of the fix**, rewriting session 1's commit messages into
   claims that `config/settings.toml` shipped an address it never shipped.

If this is ever revisited, the replacement target must be `ianmenachery@gmail.com`, and
the tag and force-push costs must be accepted explicitly.

### Correction: the Python line counts above are unqualified (2026-09-04)

Every gate record in this file quotes `git ls-files '*.py' | xargs wc -l` — 15,126 then
15,357, 15,471 and 15,738 as the session progressed. That total is **not** a measure of the
system: it folds the test suite and the Phase 0.5 throwaway diagnostics in with package
source. The entries are left as recorded; this is the breakdown they should have carried.

At `757c5df`:

| Bucket | Files | Lines | Share |
|---|---|---|---|
| `src/redline` — package source | 40 | **8,287** | 52.7% |
| `tests` | 25 | 4,606 | 29.3% |
| `scripts` | 7 | 821 | 5.2% |
| `spike` — throwaway feasibility diagnostics | 14 | 2,024 | 12.9% |
| **Total** | **86** | **15,738** | |

**The number to quote is 8,287 lines of package source.** The bare total overstates it by
~1.9x. `AGENT_BRIEF.md` section 5 now records the split commands and says to report source
only, so this does not recur.

Note: no line count has ever appeared in `README.md` — the figure existed only in this
file's gate records. Nothing in the README needed correcting.

### Annotation: `spike/` is now `spikes/` (2026-09-04)

Entries above reference `spike/*.py`, `spike/*.json` and `spike/*.log`. That directory was
renamed to `spikes/` wholesale — all 14 scripts and both committed `.md` artifacts, with
`git mv` so history follows. Those earlier paths are stale; the entries are annotated here
rather than edited, per guardrail 6.

Also corrected: the session-1 entry says "10 × `spike/*.py`" for the address purge. Ten was
the number of spike files containing the *address*; **twelve** call `set_identity`, out of
14 `.py` files in the directory. The purge count of 13 tracked files repo-wide was right.

`spikes/README.md` names what each script was for and states the four ways it sits outside
the package: not packaged (`packages.find where = ["src"]`), not linted
(`extend-exclude = ["spikes"]`), not imported by `src/`, `tests/` or `scripts/`, and not
covered. Verified: the only `spike` mentions left in `src/` were two stale path comments in
`diff/filter.py` and `valuation/guidance.py`, both repointed.

### Verified: history was NOT rewritten (2026-09-04)

Session 3 opened with "history was rewritten and force-pushed, so all prior SHAs in
STATE.md are stale." **That did not happen**, so no SHA in this file was re-resolved and
nothing was annotated as stale. Checked four ways:

| Check | Result |
|---|---|
| Every SHA recorded in this file | All 19 resolve via `git cat-file -e` |
| `master` vs `origin/master` | Both `6345ae9`; `rev-list --left-right --count` → `0 0` |
| `master` reflog | Newest entry is the original 2026-08-01 commit — no rewrite, no force |
| All four annotated tags | `eval-pre-registration-v1` → `652fa8e`, `guidance-eval-registration-v1` → `a125d51`, `v0.2.0` → `17b406a`, `v0.3.0` → `3e5775f`, all unmoved |

Annotating the entries as stale would have written a false record into the only file a
fresh session reads, so it was not done. The SHAs above remain correct and resolvable.

Related: `git log --all -S "[redacted non-owner address]"` still returns **9** commits and
`-S` on the non-owner domain returns **10**. That is the intended state, per the owner decision
recorded earlier in this file — history was deliberately left alone. A zero result there
would mean the rewrite that was explicitly declined had happened after all.

The working tree is a separate matter and *is* clean: zero hits outside the three
excluded log/spec files (`AGENT_BRIEF.md`, `STATE.md`, `scripts/ui_check.py`), which name
the tokens by design.

---

## Phase 2 — pmra (2026-09-04)

Preflight: `git -C C:/users/ianme/projects/PMRA rev-parse --show-toplevel` →
`C:/Users/ianme/projects/PMRA`. Protected branch `main`, clean, in sync with origin.
All pmra git calls were `git -C`-scoped; a bare `git` in this session's cwd resolves to
redline.

### Baseline, measured before any change

| Repo | Clarity | Clean-clone | Live proof | Claim integrity | Finding | Total |
|---|---|---|---|---|---|---|
| pmra | 2 | **0** | 2 | **1** | 2 | **7**/10 |

Clean-clone was **0, not 1**. The rule is that a README whose only stated install path
cannot be followed literally scores 0, and `make install` / `make run` was the only stated
path — `make: command not found` on this machine. Three further defects in that block,
which would have bitten even with `make` present:
`requirements.txt` is runtime-only so `pytest` was absent; `PYTHONPATH=src` is required to
start the app (`python -m research.app` → `ModuleNotFoundError`); and `cp` /
`.venv/bin/python` are POSIX-only.

Claim integrity was **1, not 2** — see below.

**Gate output, fresh venv, 2026-09-04:**

```
py -m venv <venv>
<venv>\Scripts\python -m pip install -r requirements.txt -r requirements-dev.txt -q
<venv>\Scripts\python -m pytest -q                          # 277 passed in 89s
<venv>\Scripts\python -m pytest -q --cov=research            # TOTAL 79%, floor 70 reached
<venv>\Scripts\python -m mypy src                            # Success, 14 source files
<venv>\Scripts\python -m ruff check src tests                # 49 errors (unpinned ruff 0.16.6)
<venv2>\Scripts\python -m ruff check src tests               # clean (locked ruff 0.15.17)
```

Line split: `src` **4,619** · tests 2,712 · backtest 406 · scripts 223 · all 7,960. The
README's "~4,600 LOC" is source-scoped and accurate — no correction needed, unlike redline.

### Completed

- [2026-09-04] pmra: **clean-clone 0 → 2**, branch `pass/pmra-clean-clone`, `36242b5`.
  Canonical path is now plain `python`, verified literally end to end: install exit 0, then
  277 passed, exit 0. Both requirements files listed, `PYTHONPATH=src` documented with the
  reason, POSIX forms given, and the lockfile variant added — `make install-locked` existed
  in the Makefile but appeared in neither the README prose nor its targets table, despite
  being what CI installs. `make` retained as an optional convenience wrapper.
- [2026-09-04] pmra: **claim integrity 1 → 2**, branch `pass/pmra-claim-integrity`,
  `006db3b`. Five load-bearing numbers now sit in a table beside the command that
  reproduces them offline from committed data, all verified verbatim against
  `backtest/behavioral/analyze.py` output: 4,610 (`priced rows: 4610`), 1,901
  (`distinct events: 1901`), −0.058/ct with t=−5.35, t=+1.08, and the deep-favorite
  t≈2.6 (`t=+2.64`). Two bullets that cannot be checked from the repo now say so: the
  arbitrage figures (1,796 events, ~7% overround) come from an uncommitted earlier pass,
  and the forecasting figures plus the $6.97 spend come from the gitignored flywheel DB
  (only `data/.gitkeep` is committed). Also corrected `backtest/README.md`, which claimed
  `analyze.py` "reproduces every §3 number" — it covers the behavioral pass only, and that
  sentence was what a reader would have relied on to think the arbitrage row was checkable.

### Final

| Repo | Clarity | Clean-clone | Live proof | Claim integrity | Finding | Total |
|---|---|---|---|---|---|---|
| pmra | 2 | 2 | 2 | 2 | 2 | **10**/10 |

Section 9 does not apply — pmra has no Streamlit app, and `scripts/ui_check.py` is a
redline artifact.

### Live proof: current, but the deploy pipeline is broken

`https://ian-menachery.github.io/prediction-market-research-assistant/` returns **200**, and
the served bytes are **identical** to the committed `index.html`
(md5 `490d9f19746ad308f873bb275f366363`, 46,496 bytes both sides). So it is not a stale
build — scored 2.

**But currency is coincidental.** The Pages build history:

| Commit | Date | Status |
|---|---|---|
| `5d6d88d7` | 2026-07-31 | **built** — last success |
| `2582da7c` | 2026-08-06 | **errored** — "Page build failed" |
| `cf353382` | 2026-08-06 | **building** — stuck for ~1 month |

`index.html` is byte-identical at `5d6d88d7` and at HEAD, because both later commits were
docs-only. So the last *successful* build already contained the current page. **The next
edit to `index.html` will not deploy.** `gh api .../pages` reports
`"status": "errored"`, `build_type: "legacy"`. Repo Actions runs are all green — this is the
legacy Pages builder, not CI. Not fixed: it is infrastructure, outside the pass's remit.

### Identity audit — clean, nothing to change

Classified by the local part, not the domain, as instructed.

| Check | Result |
|---|---|
| Email-shaped strings in tracked file contents | **zero** |
| `mailto:` / contact / User-Agent / maintainer fields | **zero** |
| Non-owner address tokens | **zero** |
| `.env` tracked | no — only `.env.example`, which holds no address |
| `index.html` (46 KB, the served page) | no address, no `mailto:`, no author string |
| Git author identity across all history | one only: `Ian Menachery <79431330+ian-menachery@users.noreply.github.com>` |
| Other name tokens | "Ian Menachery" ×3 (prose), "ian-menachery" ×7 (GitHub URLs) |

**Nothing found that is not an Ian Menachery identity.** The sole author address is a GitHub
noreply alias, which is the owner's and does not expose a personal mailbox. No change
proposed or made.

### Annotation: line count moved again, and the README test count was stale (2026-09-04)

The breakdown recorded earlier is superseded. `src/redline` went **8,287 → 8,335** when
`_count_axis`, `_tallest_sector` and the two axis regression tests landed
(`27dffd0`). Earlier entries are annotated, not edited.

At `pass/redline-readme-counts`:

| Bucket | Files | Lines |
|---|---|---|
| `src/redline` — package source | 40 | **8,335** |
| `tests` | 26 | 4,652 |
| `scripts` | 8 | 1,019 |
| `spikes` | 14 | 2,024 |

Separately, and more seriously: **the README claimed 254 tests while the suite was 256.**
The integer-ticks commit added two tests and the README was not updated with them, so the
repo shipped a stale count for three commits — exactly the defect the claim-integrity
iteration existed to remove, reintroduced by a later commit in the same pass. Corrected in
five places (badge, Status line, At-a-glance table, pytest bullet, install-block comment).
The lesson worth carrying: a test-count claim needs re-checking after *any* commit that
touches `tests/`, not once per pass.

### Pre-rewrite address baseline (2026-09-04)

Measured across `--all` immediately before the history rewrite, so the post-rewrite state
can be compared rather than asserted:

| Measure | Count |
|---|---|
| commits (`rev-list --count --all`) | 83 |
| local branches | 14 |
| tags | 4 |
| `-S` on the non-owner address | 9 |
| `-S` on the owner's university address | 4 |
| `-S` on the shared university domain | 12 |
| commit **trees** containing the non-owner local part | **82 of 83** |

That last row is the one that matters and is easy to misread. `-S` counts commits that
*changed* the string; the string itself sat in tracked files from the first commit until the
purge, so 82 trees carry it. The rewrite must clear all 82, which is why the verification
uses `git grep` across `rev-list --all` rather than `-S` alone. Addresses are named
by role here, not spelled out: this file is tracked and public, and `check_contacts()`
correctly flags any literal non-owner address in it.

Author/committer/tagger metadata was checked first: three identities, all the owner's, and
**no non-owner address in any metadata field** — so `--replace-text` alone suffices and
`--mailmap` is not required.

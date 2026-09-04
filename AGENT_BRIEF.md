# Agent Brief: Portfolio Pass

Point Claude Code at this file. It runs one sustained pass with an internal loop, not a
calendar cadence. It stops on its own.

Launch prompt:

```
Read AGENT_BRIEF.md. Follow it exactly, including the stop conditions.
Start by creating STATE.md with a baseline score. Work one task at a time.
```

---

## 0. Preflight

Runs before anything else. Aborts the pass on failure.

```bash
git rev-parse --show-toplevel
```

Assert the result is the repo root for the **current phase**. If it resolves to a parent
such as `C:\Users\ianme`, or to any other repo, **stop and report**. Never run a git write
command without this assertion passing.

This is not hypothetical. An empty or missing project directory causes git to resolve
*upward*: `git -C C:\users\ianme\projects\crosswalk rev-parse --git-dir` returns
`C:/Users/ianme/.git`, so `git status` there reports the home directory's branch, log and
dirty files. An agent following a selection loop mechanically would branch and commit into
the home repo.

Re-run the assertion on every phase transition, not just at startup.

---

## 1. Scope

Repos in scope, in phase order:

1. `redline` (highest visibility, leads technical applications) — protected branch `master`
2. `pmra` (leads analyst applications) — protected branch `main`
3. `dealflow` (dormant, **README and docs only, no code changes**) — protected branch `master`

Out of scope: `life-tracker`, `card-optimizer`.

**dealflow's git remote and working-tree state are owner decisions, out of scope.** The repo
has no remote (`git remote -v` is empty; `gh api repos/ian-menachery/dealflow` returns 404)
and carries uncommitted work. If a dealflow task requires resolving either, log under
Blocked and advance.

**crosswalk is excluded from all phases.** It lives at `C:\dev\crosswalk` and requires WSL2,
Python 3.14, frappe-bench and Redis to run, so it is unscoreable on clean-clone. Do not
score it, do not commit to it, and do not run git commands in
`C:\users\ianme\projects\crosswalk` — that path is empty and violates section 0.
*(Unverified: `C:\dev\crosswalk` did not exist when this brief was written. Confirm the
path before relying on it.)*

## 2. State file

Create `STATE.md` in the repo root on first run. Read it at the start of every session,
rewrite it at the end. This file is the only memory across sessions, so it must be
sufficient for a fresh agent with no context.

```markdown
# STATE

## Phase
Active phase: 1 (redline)

## Scores
| Repo | Clarity | Clean-clone | Live proof | Claim integrity | Finding | Total |
|---|---|---|---|---|---|---|
| redline | | | | | | /10 |

## Completed
- [date] repo: task, commit sha, verification result

## Blocked
- [date] repo: what blocked it, what a human needs to decide

## Do not retry
- things attempted twice and abandoned, with the reason
```

## 3. Scoring rubric

Score 0, 1, or 2 per dimension. Do not score from reading the code alone; run the check.

| Dimension | 2 requires |
|---|---|
| Clarity | README opening explains what it does and why to someone who does not know the domain, verified by reading only the first screen |
| Clean-clone | fresh venv, README steps followed literally, no undocumented fixes, exit 0 |
| Live proof | a URL in the README returns 200 and shows output, or committed screenshots exist |
| Claim integrity | every number in the README reproduced by a command run today, and the command is recorded in STATE.md |
| Finding | the README states the question asked and the result found, including null results, above the install instructions |

**Clean-clone amendment.** `requirements.txt` is the canonical install path for this repo. A
2 requires the README to state it as the **only** install command. A README instructing
`pip install -e .` scores **0**, regardless of whether the package builds — see section 5
for why that command produces a broken environment here.

## 4. Session loop

Repeat until a stop condition fires:

1. **Phase 1: `redline` only, until it scores 9 or 10.**
2. **Phase 2: `pmra` only, until it scores 9 or 10.**
3. **Phase 3: `dealflow`, README and docs only, no code changes.**

Within the active phase, select the lowest-scoring dimension; tie goes to the leftmost
rubric column. Score all in-scope repos each iteration for the log, but **never select
outside the active phase**.

Then, per iteration:

4. Write the intended change into STATE.md under Completed as `in progress` before touching
   code.
5. Make the change. One dimension only.
6. Verify: run the checks in section 5. If verification fails, revert and log under Blocked.
   Do not attempt a second approach in the same iteration.
7. Commit on branch `pass/<repo>-<dimension>`. Never commit to the protected branch.
8. Update STATE.md with the new score and the commit sha.
9. Next iteration.

## 5. Verification gates

Before any commit:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -q
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m pytest --cov --cov-report=term
```

POSIX equivalent: substitute `.venv/bin/python` for `.venv\Scripts\python`.

Also record the line count **split by role**, and report package source as the headline
number:

```bash
git ls-files 'src/redline/*.py' | xargs wc -l | tail -1   # package source — report this
git ls-files 'tests/*.py'       | xargs wc -l | tail -1
git ls-files 'scripts/*.py'     | xargs wc -l | tail -1
git ls-files 'spikes/*.py'       | xargs wc -l | tail -1   # throwaway diagnostics
git ls-files '*.py'             | xargs wc -l | tail -1   # everything, for reference only
```

A bare `git ls-files '*.py'` total is nearly double the package source, because it folds in
the test suite and the Phase 0.5 feasibility scripts. Quoting it unqualified overstates the
system by ~1.9x, and a reader who catches one inflated count discounts every other number
in the file.

**Why the gate is not `pip install -e .`.** `pyproject.toml` declares no
`[project.dependencies]`; the runtime pins live in `requirements.txt`, which itself contains
`-e .`. Installing the package alone therefore yields zero dependencies and every test fails
at import. A gate built on `pip install -e .` reports a packaging gap as a total clean-clone
failure.

Two local notes: `python` is not on PATH on this machine — only the `py` launcher — and a
working `.venv` may already exist in the repo root. Creating one at `.venv` will replace it.

Every URL in the README gets a status check. Record actual numbers in STATE.md, never carry
forward a previous run's numbers.

### 5.1 Mandatory fixes

These run after section 0 and **before any scoring iteration**. They are not subject to
phase selection. Treat the whole subsection as **claim-integrity work for redline, not
Blocked**.

`config/settings.toml:47` currently ships
`edgar_user_agent = "Redline (`[redacted non-owner address]`)"`. That is not the owner's
address, and the README claims EDGAR fair-access compliance twice on the back of it — so the
claim is currently false.

1. `config/settings.toml:47` becomes:

   ```toml
   edgar_user_agent = "Redline (ianmenachery@gmail.com)"
   ```

   That address is **the only contact permitted anywhere in the repo**.

2. The loader reads `REDLINE_EDGAR_UA` when set and falls back to the settings value.
   **Validate at load:** if the resolved string lacks `"@"`, raise `RuntimeError` naming
   `REDLINE_EDGAR_UA` and the required `AppName (you@example.com)` format. Never fall back
   to a placeholder or empty string, and never send a request without a validated contact.

   Implementation notes: `RedlineConfig.from_toml` (`src/redline/config.py`) already has an
   env-override block for `REDLINE_DB_PATH` — put the resolution there, in the same
   function, then validate. `edgar_user_agent` stays a required `str` on `PollerConfig`
   (`config.py:68`). Because step 1 keeps a real contact in `settings.toml`, load-time
   validation passes for the read-only dashboards (which never call `set_identity`) and for
   the ten `edgar.set_identity(config.poller.edgar_user_agent)` call sites: `poller.py:107`,
   `fetcher.py:462`, `eval/replay.py:157` and `:213`, `valuation/guidance.py:227`,
   `valuation/revalue.py:227` and `:354`, `valuation/validation_eval.py:126`,
   `valuation/xbrl.py:136`, `scripts/backfill_8ks.py:83`. Existing tests keep passing: five
   test files construct `PollerConfig(edgar_user_agent="Test (t@t)")`, which contains `@`,
   and four load `config/settings.toml` directly.

3. Grep the whole tree for **any** email-shaped string, case-insensitive, across all file
   types including tests, fixtures, notebooks, docs and cached responses. Anything whose
   local part is not the owner's must be replaced or removed. **Report the full list of
   files touched.** Stated as an allowlist deliberately: naming the offending address in
   this brief would republish it, since this file is tracked and public.

   Resolved at the time of writing — a non-owner address (`[redacted non-owner address]`) appeared in
   13 tracked files: `ARCHITECTURE.md`, `NOTES.md`, `config/settings.toml`, and 10
   `spikes/*.py` scripts that called `set_identity` with a hardcoded literal. All replaced.
   Scope the
   grep to tracked files (`git grep -il`) — an unscoped recursive grep over `.venv/` and the
   SQLite snapshots in `data/` times out.

4. Run:

   ```bash
   git log -S "[redacted non-owner address]" --oneline
   ```

   **Report the result. Do not rewrite history.** If the address appears in past commits,
   log that under Blocked as an owner decision. At the time of writing this returns five
   commits: `44f435e`, `d057915`, `4f5616b`, `2721135`, `e8a3733` — so the Blocked entry is
   expected, not a surprise.

5. `scripts/ui_check.py` must carry a **permanent** contact check (see section 9.1). State
   it as an allowlist, not a blocklist of specific names:

   ```python
   OWNER_ADDRESS = "ianmenachery@gmail.com"
   _EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
   # any match whose local part is not OWNER_ADDRESS is a finding
   ```

   A blocklist would have to spell the third party's surname and domain into a tracked,
   public file — the check would publish the address it exists to remove. The allowlist
   names nobody and catches strictly more: every future non-owner address, not just the
   known ones. It scans **all** tracked text files with no exclusions.

6. Document `REDLINE_EDGAR_UA` in the README install section. State that SEC EDGAR fair
   access requires a real contact and that the app raises on startup without one. This also
   satisfies clean-clone, which currently passes only by accident.

## 6. Guardrails

1. No new features. If a fix requires new capability, log it under Blocked and move on.
2. No dependency additions or version bumps. Ever. **Relocating existing pins between
   `requirements.txt` and `pyproject.toml` is out of scope, even though it is not a version
   change.** If `pyproject` dependency metadata comes up, log under Blocked and continue.
3. Diff ceiling of 400 lines per commit. Over that, split or abandon.
4. Tests must pass before commit. Never commit with a failing suite, never mark a test skip
   to get green.
5. No force push, no history rewrite, no changes to the protected branch, no changes to CI
   config. **No `git add -A` and no `git add .` at any point — stage named paths only.**
6. Never edit `STATE.md` history. Append only.
7. Two failed attempts at the same dimension means it goes in Do not retry. No third
   attempt.
8. If a decision requires taste or judgment about how something looks, stop and log it. Do
   not guess.

## 7. Stop conditions

Stop and write a summary when any of these is true:

- **`redline` and `pmra` both at 9 or 10, `dealflow`'s README at 2 on clarity and finding,
  and `scripts/ui_check.py` clean**
- twelve iterations completed in one session
- three consecutive iterations ended in Blocked
- the same dimension has been selected three times across sessions

Phase 3 completes when the dealflow README scores 2 on clarity and finding, regardless of
the other three dimensions.

## 8. What this cannot do

The agent can verify claims, fix clean-clone failures, rewrite READMEs, and implement the
design tokens in section 9. It cannot judge whether the result looks good, because it cannot
see the rendered dashboards. Section 9 is written as explicit tokens for that reason. Review
a screenshot yourself once per session and correct the tokens directly.

---

## 9. Design direction: the Redline dashboards

This repo hosts **two** Streamlit apps, not one:

- `src/redline/dashboard/app.py` — **redline-edgar**, the disclosure monitor (single page)
- `src/redline/dashboard/valuation_app.py` — **redline-valuations**, a four-page nav app

They share `src/redline/dashboard/ui.py` (theme constants, `page_css()`, Altair builders) and
`src/redline/dashboard/data.py` (read-only queries, formatters, user-facing labels).

**Scope note.** The six colors, two typefaces and table treatment are **shared and live in
`ui.py`**. Both apps consume them. **No app defines its own colors.** At the time of writing
`app.py` violates this with two inline `style="color:#5d6d7e"` spans; `valuation_app.py` and
`data.py` contain zero hex values and must stay that way.

The tells, all of which must go:

- the default `#FF4B4B` accent and Source Sans Pro
- a row of `st.metric` cards as the top of the page
- emoji in titles, headers, or the page icon
- a sidebar of radio buttons used as navigation — **if `valuation_app.py` navigates with
  `st.sidebar.radio`, replace it with native multipage via `st.navigation` and `st.Page`
  rather than restyling the radio group**
- Plotly default colorway, default gridlines, boxed legends
- `st.success` / `st.info` colored callout boxes
- full-bleed `layout="wide"` with no content max-width
- any "built with" footer

**Concept.** Redline is named after marking up a document, and the underlying material is
legal filings. So the interface behaves like an annotated document, not a dashboard: a
primary reading column with a narrower margin column for annotations and flags. Red appears
only as an annotation, never as decoration.

**Palette.** Six values for the interface, no others. Categorical chart series are
the one exception — see Charts.

```
paper     #F7F8F7   background, cool white, not cream
ink       #16191C   primary text
graphite  #5A6169   secondary text, axis labels
rule      #DDE1E0   dividers, chart gridlines
redline   #B4232A   flags, negative deltas, strikethrough only
ledger    #2C5A63   the single positive/emphasis hue
```

**Type.** Two families, clearly distinct roles.

- Public Sans, weights 400 and 600, for all prose, headings, labels, and UI. It is the
  federal design system face, which is the right register for an SEC tool.
- IBM Plex Mono, weight 400, for numeric figures only. Never for labels, headings, or
  captions. Enable `font-variant-numeric: tabular-nums` so columns align.

Type scale: 13 / 15 / 18 / 24 / 32. Sentence case throughout. No all-caps labels, no
letter-spaced eyebrows above headings.

**Layout — `app.py`** gets the full annotated-document treatment: a reading column plus a
margin column for flags, via `st.columns([3, 1])`.

```
+------------------------------------------------------------+
|  Redline                                    as of 09-04     |
|  ----------------------------------------------------------  |
|                                                              |
|  What this shows, two lines of plain prose.                  |
|                                                              |
|  +------------------------------------+  +----------------+  |
|  |  Filing stream                     |  | Flags          |  |
|  |  date  form  issuer   delta        |  |                |  |
|  |  ----  ----  ------   -----        |  | 3 guidance     |  |
|  |  09-02  8-K  ACME     -4.2%        |  |   revisions    |  |
|  |  09-01  4    ACME     +12k sh      |  |                |  |
|  |                                    |  | 1 insider      |  |
|  +------------------------------------+  +----------------+  |
|                                                              |
|  Valuation                                                   |
|  [chart, one hue, no gridlines except baseline]              |
+------------------------------------------------------------+
```

**Layout — `valuation_app.py`** gets the shared tokens and the dense mono-figure tables but
is **single column, no margin rail**. The reason, stated inline so it is not re-litigated: a
rail on all four pages is decoration, and section 9 requires structural devices to encode
information.

Content constrained to 1080px, left aligned, generous left margin.

**Charts.** One hue, drawn from ledger or graphite, for **single-series charts and
continuous encodings**. **Okabe-Ito, in fixed order, for categorical series** — the
original "one hue per chart" wording was written for single-series charts and should not
have displaced a colorblind-safe categorical palette. One hue cannot separate three
categories without forcing a reader to infer identity from position, and rank-dependent
identity is exactly what a fixed order prevents. **Redline is reserved for flagged points
in both cases** and is never a series color.

Legends stay **unboxed** — no border, no fill, top-anchored, graphite labels. Prefer a
direct label on the series where one will do, but an unboxed legend on a genuinely
categorical chart is correct, not a fallback. Remove the y gridlines, keep a single
baseline rule in `rule`. No chart titles inside the plot, use a text heading above it.

The sanctioned set is enforced by `PALETTE` in `scripts/ui_check.py`: any hex literal in
the dashboard package or `.streamlit/config.toml` outside it is a finding.

**Boldness budget.** The filing stream table is the memorable element: dense, tabular, mono
figures, tight row rhythm. Everything else stays quiet. No cards, no shadows, no gradients,
one border radius value of 0 on tables and 2px on nothing else.

**Implementation.** `.streamlit/config.toml` for base theme, one injected CSS block for fonts
and the table treatment. Do not scatter `unsafe_allow_html` through the app; one block at
startup — `ui.page_css()`, already consumed by both apps.

```toml
[theme]
base = "light"
backgroundColor = "#F7F8F7"
secondaryBackgroundColor = "#F0F2F1"
textColor = "#16191C"
primaryColor = "#2C5A63"
```

**Copy.** Plain verbs, sentence case. An empty state says what would appear here and how to
trigger it, not "No data available."

### Commit sequence

```
commit 1  ui.py: palette constants, fonts CSS block, .streamlit/config.toml
commit 2  valuation_app.py: layout, remove st.metric row, remove callouts
commit 3  app.py: same treatment plus the margin column
```

Each commit must pass `scripts/ui_check.py` before the next begins.

### 9.1 `scripts/ui_check.py`

A standing check, not a one-off. It must keep passing after the pass ends.

`FORBIDDEN` maps a regex to the reason it is banned, scanned over tracked text files:

```python
FORBIDDEN = {
    r"#FF4B4B":            "default Streamlit accent",
    r"Source Sans":        "default Streamlit typeface",
    r"st\.success":        "colored callout box",
    r"st\.info":           "colored callout box",
    r"built with":         "vanity footer",
}

# Contacts are an allowlist, handled separately by check_contacts() — see 5.1.5.
OWNER_ADDRESS = "ianmenachery@gmail.com"
```

Per-entrypoint checks loop over both apps and prefix every failure with the filename:

```python
ENTRYPOINTS = ("app.py", "valuation_app.py")   # under src/redline/dashboard/

for name in ENTRYPOINTS:
    # wide layout must be paired with a max-width constraint
    # expander count must not exceed MAX_EXPANDERS_PER_APP
    # no plotly default template
    ...  # failures reported as f"{name}: {reason}"
```

The `tabular-nums` check runs against **`ui.py` only**, outside that loop: both apps render
figures through `ui.py`, so a per-entrypoint check would false-fail.

`MAX_EXPANDERS_PER_APP` is a judgment call and needs the owner's number. Per guardrail 8 the
agent must not invent it — `app.py` currently has four expander sites
(`_render_hero` "About this project", sidebar "Glossary", per-card "Show details", nested
"Underlying analysis") and `valuation_app.py` has one ("How this was modeled"). Log the
threshold under Blocked until set.

*(This subsection was authored with the brief. Neither `scripts/ui_check.py` nor a prior
§9.1 existed in the repo, so the per-entrypoint loop is written in its final form rather
than as a patch to an absent single-entrypoint block.)*

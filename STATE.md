# STATE

## Phase
Active phase: **1 (redline)**. Phase 2 = pmra, Phase 3 = dealflow (README/docs only).
crosswalk is excluded from all phases (AGENT_BRIEF.md §1).

## Scores

Measured 2026-09-04 by running the §5 gate, not by reading code.

| Repo | Clarity | Clean-clone | Live proof | Claim integrity | Finding | Total |
|---|---|---|---|---|---|---|
| redline | 1 | 2 | 2 | 2 | 1 | **8**/10 |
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

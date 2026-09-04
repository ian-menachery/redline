# spikes/

Throwaway feasibility diagnostics from Phase 0 / 0.5, kept as a record of what was
probed and when. **None of this is part of the `redline` package.**

- Not packaged. `pyproject.toml` sets `[tool.setuptools.packages.find] where = ["src"]`,
  so nothing here ships in a build.
- Not linted. `extend-exclude = ["spikes"]` — these are a historical record, not code
  anyone maintains. They carry 7 ruff findings and that is fine.
- Not imported. Nothing in `src/`, `tests/` or `scripts/` imports from here; the
  dependency runs one way only, with 4 of these scripts importing `redline`.
- Not tested, and excluded from coverage.

Several scripts call `edgar.set_identity(...)` with a hardcoded contact string rather than
reading `RedlineConfig`, because they predate the loader. Those literals were all replaced
with the owner's address; the standing check in `scripts/ui_check.py` keeps any other
contact from reappearing.

## What each one was for

| Script | Purpose |
|---|---|
| `discover.py` | edgartools API discovery — first pass at what the library exposes |
| `verify.py` | Targeted edgartools verification across the four filing types |
| `verify_ciks.py` | Confirm every watchlist ticker resolves to its expected CIK |
| `probe_10q.py` | Deeper 10-Q section-access probe |
| `probe_form4_10b5_1.py` | Whether the 10b5-1 plan indicator is reachable on Form 4 |
| `form4_distribution.py` | Form 4 distribution inspection — the correlator's base-rate problem |
| `pltr_10k_riskdiff_spike.py` | PLTR FY22 vs FY23 Risk Factors diff — the stickiness evidence |
| `stage2_dryrun.py` | Stage 2 gate dry-run on gpt-4o-mini (Phase 0.5 only) |
| `smoke_llm_client.py` | Phase 1 entry smoke test against the real LLM client |
| `backfill_prior.py` | One-shot: backfill PLTR Q3 2025 10-Q as a diff comparison base |
| `backfill_guidance.py` | Targeted backfill of item-2.02 8-Ks for the guidance panel |
| `guidance_8k_feasibility.py` | 8-K earnings-exhibit guidance feasibility gate (passed, 0.80) |
| `valuation_feasibility.py` | DCF feasibility gate — established the XBRL spine is clean |
| `growthname_feasibility.py` | Reverse-DCF gate for the monitored names (failed 1/4, documented) |

## Committed outputs

`pltr_10k_riskdiff.md` and `pltr_10k_riskdiff_gated.md` are the two artifacts the README
links as evidence. Every other output (`*.json`, `*.log`) is gitignored, which is why the
README's "What I learned" figures are labelled non-reproducible from a clean clone.

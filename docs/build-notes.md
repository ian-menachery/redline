# Build notes

Moved out of the README so the front page stays short. Nothing here changes the headline result in [`EVAL.md`](../EVAL.md).

## What I learned

Five things that didn't show up in the planning docs but emerged during the build.

> **Provenance.** The figures in this section came from Phase 0.5 feasibility runs whose
> raw outputs (`spikes/*.json`, `spikes/*.log`) are gitignored, so they are **not
> reproducible from a clean clone** — read them as build notes, not verified results. The
> two committed artifacts behind item 1 are
> [`spikes/pltr_10k_riskdiff.md`](../spikes/pltr_10k_riskdiff.md) and
> [`spikes/pltr_10k_riskdiff_gated.md`](../spikes/pltr_10k_riskdiff_gated.md). The test and
> coverage counts and everything in [`EVAL.md`](../EVAL.md) are separate, and those
> *are* reproducible.

1. **Risk Factors stickiness is even higher than I assumed.** Two consecutive PLTR 10-Qs were ~99% identical at the paragraph level — only dates, dollar amounts, percentages, and headcount changed within otherwise identical sentences. The canonical-token normalization step was the right call, but its effectiveness varies sharply: it eliminated ~50 cosmetic-only diffs in 10-Q-vs-10-Q but only 3 of 117 in 10-K-vs-10-K. **10-K-vs-10-K is signal-dominated; 10-Q-vs-10-Q is noise-dominated.**

2. **The diff Stage 2 prompt over-flags.** My own first-pass scan of 17 PLTR FY22→FY23 chunks called ~29% substantive; the Stage 2 gate called 56%. The gate prompt needs further tightening, and the diff stage has no measured precision yet. How the comparison was made: 17 chunks from the PLTR FY22-to-FY23 Risk Factors diff, my own first-pass read against the Stage 2 gate's verdicts. It is one filing pair and one reader, so it shows the gate is looser than a person, not by how much on other filings. Documented in [`NOTES.md`](../NOTES.md) §1.

3. **Form 4 `insider_name` includes issuer-name placeholders for some filings.** These polluted the correlator's discretionary set with $0.10/share "sales" that aren't real open-market transactions. A parser fix landed (see `NOTES.md` §11).

4. **The 10b5-1 footnote regex hit-rate varies by issuer.** 73% for PLTR vs 48% for VRTX in the same 3-month window. The hit-rate alone isn't a reliable plan-vs-discretionary classifier — it depends on filer-template conventions. Treat the footnote scan as a signal, not a decision rule.

5. **Pre-registration discipline actually catches things.** The PLTR Karp miss is the most informative single result in the eval, and it's only informative *because* the criterion was locked before the data was inspected.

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
| **Total real LLM spend** | **$2.00** (under a $3 hard cap) |

When the OpenAI quota ran out, the 8-K guidance extraction ran on the automatic Anthropic fallover.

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
verified. The per-activity rows come from the same operational DB; the two marked `~` are rounded.

## Directions not taken

Listed with effort and value in [`ROADMAP.md`](../ROADMAP.md): a labeled evaluation of the Stage 2 gate, extracting the 10b5-1 plan adoption date, Form 144 ingestion, a live operation log, and email/push alerts.

"""Tests for the dashboard read layer: the shared formatters in
``redline.dashboard.data``, plus the pipeline-funnel query in ``app`` whose
monotonicity they are rendered under."""
from __future__ import annotations

from redline.dashboard.app import _pipeline_counts
from redline.dashboard.data import (
    _FLAG_REASON_LABELS,
    _FLAG_REASON_PLURALS,
    _humanize_flag_reason_count,
    md_escape,
)
from redline.storage.db import connect
from redline.storage.schema import init_full_schema, seed_watchlist_from_yaml


def test_md_escape_neutralizes_dollar_latex():
    # Streamlit renders paired '$' as KaTeX; escaping stops amounts garbling.
    assert md_escape("$5B + $6B") == "\\$5B + \\$6B"
    assert md_escape("one $ only") == "one \\$ only"       # lone '$' still escaped (no-op visually)
    assert md_escape("no dollars here") == "no dollars here"
    assert md_escape("") == ""


def test_flag_reason_dicts_agree():
    """The singular and plural tables must describe the same reason set.

    ``_humanize_flag_reason_count`` reads one to decide and the other to render.
    Adding a reason to only one of them used to be a KeyError at render time
    that took the whole findings view down; this catches it at the source.
    """
    assert set(_FLAG_REASON_LABELS) == set(_FLAG_REASON_PLURALS)


def test_humanize_flag_reason_count_survives_an_unknown_reason():
    assert _humanize_flag_reason_count("not_a_reason", 1) == "flag"
    assert _humanize_flag_reason_count("not_a_reason", 3) == "flags"
    assert _humanize_flag_reason_count(None, 2) == "flags"


def test_humanize_flag_reason_count_uses_the_stated_plurals():
    assert _humanize_flag_reason_count("diff_material", 1) == "disclosure change"
    assert _humanize_flag_reason_count("diff_material", 2) == "disclosure changes"
    # Not a regular noun: naive "s"-suffixing gives "unusual insider activitys".
    assert _humanize_flag_reason_count("correlator_anomaly", 2) == (
        "unusual insider-activity flags"
    )


# ---- pipeline funnel ------------------------------------------------------

_WATCHLIST_YAML = """
- cik: "0001321655"
  ticker: PLTR
  name: Palantir
  sector: tech
"""


def _funnel_db(tmp_path):
    conn = connect(tmp_path / "funnel.db")
    init_full_schema(conn)
    # filings_seen.cik is a FK onto watchlist, so the company has to exist first.
    wl = tmp_path / "watchlist.yaml"
    wl.write_text(_WATCHLIST_YAML, encoding="utf-8")
    seed_watchlist_from_yaml(conn, wl)
    for accession, filing_type, status in (
        ("a-fetched",  "10-Q", "fetched"),
        ("b-parsed",   "10-Q", "parsed"),
        ("c-analyzed", "10-K", "analyzed"),
        ("d-flagged",  "8-K",  "analyzed"),
    ):
        conn.execute(
            "INSERT INTO filings_seen (accession, cik, filing_type, filed_at, "
            "status, retry_count, discovered_at) VALUES (?, ?, ?, ?, ?, 0, ?)",
            (accession, "0001321655", filing_type, "2026-05-01", status,
             "2026-05-01T00:00:00Z"),
        )
    conn.execute(
        "INSERT INTO flagged_events (accession, flag_reason, diff_summary, "
        "correlator_payload, materiality_max, flagged_at) "
        "VALUES (?, 'correlator_anomaly', NULL, '{}', 0.9, ?)",
        ("d-flagged", "2026-05-01T00:00:00Z"),
    )
    return conn


def test_pipeline_counts_are_cumulative_and_monotonic(tmp_path):
    conn = _funnel_db(tmp_path)
    try:
        counts = _pipeline_counts(conn)
    finally:
        conn.close()

    assert counts == {"fetched": 4, "parsed": 3, "analyzed": 2, "flagged": 1}
    stages = [counts[k] for k in ("fetched", "parsed", "analyzed", "flagged")]
    assert stages == sorted(stages, reverse=True), counts


def test_pipeline_counts_do_not_mask_an_inconsistent_db(tmp_path):
    """The regression this replaced: a flagged filing left at 'parsed' counted
    under Flagged while being excluded from Analyzed, so the bar chart drew a
    funnel that widened at the bottom."""
    conn = _funnel_db(tmp_path)
    try:
        # Two more 8-Ks flagged by the correlator but left at 'parsed' — the
        # pre-sweep state. Flagged then counts 3 against an Analyzed of 2.
        for accession in ("e-stuck", "f-stuck"):
            conn.execute(
                "INSERT INTO filings_seen (accession, cik, filing_type, filed_at, "
                "status, retry_count, discovered_at) "
                "VALUES (?, ?, '8-K', '2026-05-01', 'parsed', 0, ?)",
                (accession, "0001321655", "2026-05-01T00:00:00Z"),
            )
            conn.execute(
                "INSERT INTO flagged_events (accession, flag_reason, diff_summary, "
                "correlator_payload, materiality_max, flagged_at) "
                "VALUES (?, 'correlator_anomaly', NULL, '{}', 0.9, ?)",
                (accession, "2026-05-01T00:00:00Z"),
            )
        counts = _pipeline_counts(conn)
    finally:
        conn.close()

    # The query cannot repair an inconsistent DB, and shouldn't try: masking the
    # inversion here would have hidden the correlator bug instead of surfacing
    # it. The sweep is what keeps this state from arising — see
    # test_a_flagged_8k_ends_the_run_at_analyzed in test_correlator.py.
    assert counts["flagged"] == 3
    assert counts["analyzed"] == 2

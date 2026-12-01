"""Tests for the pure Altair chart builders (``redline.dashboard.ui``).

Each builder must produce a valid Vega-Lite spec from representative data and
degrade gracefully on empty input (dashboards render live from snapshots that
may be sparse). We assert the spec compiles, not pixels.
"""
from __future__ import annotations

import pytest

from redline.dashboard import ui

_PROJ = [
    {"year": i, "revenue_growth": 0.08, "revenue": 1.1e10, "ebit": 3.3e9,
     "nopat": 2.6e9, "fcf": 3.1e9, "pv": 2.9e9}
    for i in range(1, 6)
]
_BASE_RESULT = {"pv_explicit": 5.9e9, "pv_terminal": 1.24e11, "enterprise_value": 1.3e11,
                "equity_value": 1.25e11, "per_share": 483.0, "terminal_value_fraction": 0.95}
_SENS = {"wacc": [[0.04, 620.0], [0.06, 483.0], [0.08, 360.0]],
         "revenue_growth_shift": [[-0.02, 410.0], [0.0, 483.0], [0.02, 560.0]]}


def _ok(chart) -> None:
    spec = ui.chart_to_spec(chart)
    assert isinstance(spec, dict) and ("mark" in spec or "layer" in spec or "encoding" in spec)


def test_range_bar_with_and_without_reference():
    _ok(ui.range_bar(ticker="VRTX", bear=352, base=483, bull=592, reference=490.39))
    _ok(ui.range_bar(ticker="X", bear=1.0, base=2.0, bull=3.0, reference=None))


def test_fcf_projection():
    _ok(ui.fcf_projection(_PROJ))


def test_ev_split():
    _ok(ui.ev_split(_BASE_RESULT))


def test_sensitivity_tornado_and_empty():
    _ok(ui.sensitivity_tornado(_SENS, base_per_share=483.0))
    _ok(ui.sensitivity_tornado({}, base_per_share=483.0))


def test_sensitivity_tornado_layout_scales_and_pads():
    # Regression: at a fixed 140px with a 20px bar the two rows overlapped in a
    # narrow column. Height must scale with driver count and bars be band-padded.
    spec = ui.chart_to_spec(ui.sensitivity_tornado(_SENS, base_per_share=483.0))
    assert spec.get("height", 0) >= 170          # 2 drivers -> 180 (was 140)
    assert "paddingInner" in str(spec)            # band padding so rows separate


def test_ev_split_height_not_cramped():
    spec = ui.chart_to_spec(ui.ev_split(_BASE_RESULT))
    assert spec.get("height", 0) >= 120           # was a cramped 90


def test_materiality_hist_and_empty():
    _ok(ui.materiality_hist([0.9, 0.6, 0.8, 0.3]))
    _ok(ui.materiality_hist([]))


def test_form4_timeline_and_empty():
    _ok(ui.form4_timeline([
        {"trade_date": "2026-05-01", "shares": 1000, "code": "S", "insider_name": "K"},
        {"trade_date": "2026-05-03", "shares": 500, "code": "P", "insider_name": "L"},
    ]))
    _ok(ui.form4_timeline([]))


def test_pipeline_funnel():
    _ok(ui.pipeline_funnel([("Fetched", 8), ("Parsed", 8), ("Analyzed", 6), ("Flagged", 3)]))


def test_page_css_is_style_block():
    css = ui.page_css()
    assert css.strip().startswith("<style>") and css.strip().endswith("</style>")
    # one shared severity/chip system + both typefaces + the content measure,
    # so the two apps cannot drift apart visually
    for token in ("severity-major", "severity-notable", "topic-chip", "Public Sans",
                  "IBM Plex Mono", "tabular-nums", "max-width"):
        assert token in css


def test_chart_unit_labels_present():
    # units/scale must be explicit, not bare "$"
    spec = ui.chart_to_spec(ui.fcf_projection(_PROJ))
    assert "Amount (USD)" in str(spec)
    assert "Materiality (0" in str(ui.chart_to_spec(ui.materiality_hist([0.5])))


def test_watchlist_by_sector_and_empty():
    _ok(ui.watchlist_by_sector([{"sector": "tech"}, {"sector": "tech"}, {"sector": "financials"}]))
    _ok(ui.watchlist_by_sector([]))


def _count_axes(chart):
    """Every axis on ``chart`` that carries an explicit tick-value list."""
    spec = ui.chart_to_spec(chart)
    return [v["axis"] for v in spec["encoding"].values()
            if isinstance(v, dict) and isinstance(v.get("axis"), dict)
            and "values" in v["axis"]]


@pytest.mark.parametrize("chart, top", [
    (ui.watchlist_by_sector([{"sector": "tech"}, {"sector": "tech"},
                             {"sector": "financials"}, {"sector": "financials"}]), 2),
    (ui.pipeline_funnel([("Fetched", 8), ("Parsed", 8),
                         ("Analyzed", 6), ("Flagged", 3)]), 8),
    (ui.materiality_hist([0.9, 0.6, 0.8]), 1),
    # Regression: the operational DB carries 110 filings. A per-integer axis put
    # 111 labels on a ~700px axis; the step is what bounds the label count.
    (ui.pipeline_funnel([("Fetched", 110), ("Parsed", 90),
                         ("Analyzed", 37), ("Flagged", 12)]), 110),
])
def test_count_axes_use_bounded_integer_ticks(chart, top):
    # Regression: with 4 sectors x 2 companies the sector chart's x-axis rendered
    # "0.0 0.1 ... 2.0" — fractional ticks for a tally, which reads as a rate.
    # Every count-valued axis must drop the decimals *and* stay legible at scale.
    axes = _count_axes(chart)
    assert axes, "no count axis carried explicit tick values"
    for axis in axes:
        values = axis["values"]
        # Enumerated, not hinted: tickMinStep alone is ignored by the bundled
        # renderer and format="d" then yields duplicate labels.
        assert all(isinstance(v, int) for v in values)
        assert axis["format"] == "d"
        assert values[0] == 0
        assert len(values) <= ui._MAX_COUNT_TICKS, f"{len(values)} tick labels"
        steps = {b - a for a, b in zip(values, values[1:], strict=False)}
        assert len(steps) == 1, f"non-uniform tick step: {sorted(steps)}"
        assert values[-1] >= top, "the last tick must reach the tallest bar"


def test_materiality_axis_covers_clustered_scores():
    # The y-tick range is derived from a Python re-bin, not from Vega's actual
    # binning. _tallest_bin is only ever an over-estimate over the [0, 1] domain,
    # so the axis must still span every score however tightly they cluster.
    scores = [0.61, 0.62, 0.63]
    for axis in _count_axes(ui.materiality_hist(scores)):
        assert axis["values"][-1] >= ui._tallest_bin(scores)
        assert ui._tallest_bin(scores) >= 1


def test_materiality_score_axis_stays_fractional():
    # The x axis is a 0-1 materiality score, not a count — it must NOT be
    # forced to integer ticks, or the whole distribution collapses to two bins.
    spec = ui.chart_to_spec(ui.materiality_hist([0.55, 0.62, 0.9]))
    assert "Materiality (0" in str(spec["encoding"]["x"])
    assert "tickMinStep" not in str(spec["encoding"]["x"])


def test_page_css_reaches_streamlit_generated_elements():
    # Regression, and the reason is not guessable from the selector alone.
    # Streamlit nests a generated-class div inside .stMarkdown that re-declares
    # font-family, so styling the wrapper alone loses and every paragraph falls
    # back to the default face. The selector used to read [class*="css"], which
    # matched the old css-1a2b3c class names and silently stopped matching when
    # they became st-emotion-cache-1a2b3c. scripts/ui_check.py greps source text
    # and cannot see a rendered-font regression, so it is pinned here.
    css = ui.page_css()
    assert '[class*="st-emotion-cache"]' in css
    # Headings need their own rule: Streamlit styles the bare h1..h6 elements,
    # which beats anything inherited from the wrapper.
    assert ":is(h1, h2, h3, h4, h5, h6)" in css


def test_page_css_exempts_material_icon_spans():
    # Streamlit draws expander and sidebar-collapse arrows as Material Symbols
    # *ligatures* — the span's text content is literally "keyboard_arrow_right".
    # Overriding font-family on those spans renders the ligature name as prose
    # across the whole UI. Dropping this :not() is a visible break, so pin it.
    assert '[class*="st-emotion-cache"]:not([data-testid="stIconMaterial"])' in ui.page_css()

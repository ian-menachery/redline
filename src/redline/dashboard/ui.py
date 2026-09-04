"""Shared dashboard UI: pure Altair chart builders + theme constants.

Every function here is **pure** — it takes plain data and returns an
``alt.Chart``. No Streamlit calls, no DB, no engine import — so the builders are
unit-testable and safe to import into any dashboard/page (Altair ships with
Streamlit, so no new dependency).

Design: the interface behaves like an annotated document, not a dashboard. Six
palette values for the interface itself, plus Okabe-Ito for categorical chart
series; ``redline`` is reserved for flags and negative deltas and never used
decoratively. Prose and labels are Public Sans, numeric figures are IBM Plex
Mono with tabular figures so columns align. Single-series charts and continuous
encodings carry one hue, categorical series carry Okabe-Ito, and no chart draws
gridlines beyond a single baseline rule. Both dashboards consume these tokens;
neither defines a color of its own.
"""
from __future__ import annotations

from typing import Any

import altair as alt

# --- palette ---------------------------------------------------------------
# Six values, no others. Adding a seventh is a design change, not a tweak.
PAPER = "#F7F8F7"      # background, cool white
INK = "#16191C"        # primary text
GRAPHITE = "#5A6169"   # secondary text, axis labels, secondary series
RULE = "#DDE1E0"       # dividers, chart baseline
REDLINE = "#B4232A"    # flags, negative deltas, strikethrough only
LEDGER = "#2C5A63"     # the single positive/emphasis hue

# Categorical series get Okabe-Ito, which is colorblind-safe by construction, in
# a fixed order so a series' identity never depends on its rank. The six values
# above cannot do this job: reducing a 3-category encoding to one hue plus
# graphite forces a reader to infer identity from position. Single-series charts
# and continuous encodings still use LEDGER; REDLINE stays reserved for flagged
# points in both cases.
CATEGORICAL = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9",
               "#D55E00", "#F0E442", "#000000"]

_FONT = "Public Sans, -apple-system, Segoe UI, sans-serif"
_MONO = "IBM Plex Mono, ui-monospace, SFMono-Regular, monospace"

# Histogram bin count, shared by the chart and its y-axis tick calculation.
_HIST_BINS = 10

# Content column cap. The reading column plus its margin rail sit inside this.
_CONTENT_MAX_PX = 1080


def page_css() -> str:
    """Shared page CSS for both dashboards: the two typefaces, the content
    max-width, and the table treatment.

    Kept here (a module both apps already import) rather than in a new module, so
    adding it needs no ``requirements.txt`` bump on Streamlit Cloud. Injected once
    at startup by each app — ``unsafe_allow_html`` appears in exactly those two
    places and nowhere else.

    Numeric figures get ``tabular-nums`` so digits are fixed-width and columns
    line up; ``.figure`` is the hook for that, and it is the only place the mono
    face is allowed.
    """
    return f"""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Public+Sans:wght@400;600&family=IBM+Plex+Mono:wght@400&display=swap');

  html, body, [class*="css"], .stMarkdown, .stDataFrame {{
    font-family: 'Public Sans', -apple-system, 'Segoe UI', sans-serif;
    color: {INK};
  }}
  /* Constrain the reading column; a full-bleed page has no measure. */
  .block-container {{
    max-width: {_CONTENT_MAX_PX}px;
    padding-top: 2.5rem;
  }}
  /* Figures only — never labels, headings or captions. */
  .figure, .stDataFrame td, .stDataFrame th {{
    font-family: 'IBM Plex Mono', ui-monospace, monospace;
    font-variant-numeric: tabular-nums;
  }}
  /* The filing table is the memorable element: dense, square, tight rhythm. */
  .stDataFrame table {{ border-radius: 0; font-size: 13px; }}
  .stDataFrame td, .stDataFrame th {{
    padding: 3px 10px; border-bottom: 1px solid {RULE};
  }}
  .stDataFrame th {{
    font-family: 'Public Sans', sans-serif; font-weight: 600;
    color: {GRAPHITE}; font-variant-numeric: normal;
  }}
  /* Annotations, not badges. Sentence case, no pill, no letter-spacing. */
  .severity-pill {{
    display: inline-block; border-radius: 0; padding: 0 0 0 8px;
    border-left: 3px solid {RULE}; margin-right: 10px;
    font-size: 13px; font-weight: 600; vertical-align: middle;
  }}
  .severity-major   {{ border-left-color: {REDLINE}; color: {REDLINE}; }}
  .severity-notable {{ border-left-color: {LEDGER}; color: {LEDGER}; }}
  .severity-minor   {{ border-left-color: {RULE}; color: {GRAPHITE}; }}
  .severity-routine {{ border-left-color: {RULE}; color: {GRAPHITE}; }}
  .topic-chip {{
    display: inline-block; border: 1px solid {RULE}; border-radius: 0;
    color: {GRAPHITE}; padding: 1px 8px; font-size: 13px; margin: 3px 4px 3px 0;
  }}
  .meta-row {{ color: {GRAPHITE}; font-size: 13px; margin: 4px 0 6px; }}
  /* Inline secondary text. Exists so no app has to name a color inline. */
  .dim {{ color: {GRAPHITE}; }}
  .meta-row strong {{ color: {INK}; font-weight: 600; }}
  hr {{ border-color: {RULE} !important; }}
</style>
"""


def _themed(chart: Any, *, height: int = 240) -> alt.Chart:
    """Apply the shared chart treatment to a ``Chart`` or ``LayerChart``.

    No gridlines: a grid is decoration when the marks are already labelled. The
    x domain stays as a single baseline rule in ``rule``, which is the one
    structural line a reader needs.
    """
    return (
        chart.properties(height=height)
        .configure_view(strokeWidth=0)
        .configure_axisY(grid=False, domain=False, ticks=False,
                         labelColor=GRAPHITE, titleColor=GRAPHITE,
                         labelFont=_FONT, titleFont=_FONT, labelFontSize=13)
        .configure_axisX(grid=False, domain=True, domainColor=RULE, tickSize=0,
                         labelColor=GRAPHITE, titleColor=GRAPHITE,
                         labelFont=_MONO, titleFont=_FONT, labelFontSize=13)
        .configure_legend(labelFont=_FONT, titleFont=_FONT, orient="top",
                          labelColor=GRAPHITE, strokeColor=None, fillColor=None,
                          padding=0, offset=8, labelFontSize=13)
        .configure_title(font=_FONT, fontSize=15, fontWeight=600,
                         anchor="start", color=INK, offset=10)
    )


def _tallest_sector(rows: list[dict]) -> int:
    """Largest per-sector company count, for the sector chart's tick range."""
    counts: dict[str, int] = {}
    for r in rows:
        key = str(r.get("sector", "?"))
        counts[key] = counts.get(key, 0) + 1
    return max(counts.values(), default=1)


def _count_axis(title: str, max_value: int) -> alt.Axis:
    """Axis for an integer-valued count, with the ticks stated explicitly.

    A small count domain otherwise renders fractional ticks: 4 sectors holding 2
    companies each gave ``0.0 0.1 ... 2.0``, which reads as a rate, not a tally.
    ``tickMinStep`` alone does not fix it — the renderer bundled with Streamlit
    ignores the hint and ``format="d"`` then rounds the sub-integer positions
    into *duplicate* labels (``1 1 2 2``), which is worse than the decimals.

    So the tick values are enumerated. ``max_value`` is the largest count the
    chart plots; a floor of 1 keeps a single tick on an all-zero chart.
    """
    top = max(int(max_value), 1)
    return alt.Axis(title=title, values=list(range(top + 1)), format="d",
                    tickMinStep=1)


# --- valuation charts ------------------------------------------------------

def range_bar(*, ticker: str, bear: float, base: float, bull: float,
              reference: float | None) -> alt.Chart:
    """Bear→bull modeled range with a base-case tick and a reference-price mark.
    One company, one $/share axis; direct-labeled (no legend needed)."""
    span = alt.Chart(
        alt.Data(values=[{"low": bear, "high": bull, "ticker": ticker}])
    ).mark_bar(size=18, color=LEDGER).encode(
        x=alt.X("low:Q", title="Value per share ($)", scale=alt.Scale(zero=False)),
        x2="high:Q",
        tooltip=[alt.Tooltip("low:Q", title="Conservative", format="$,.0f"),
                 alt.Tooltip("high:Q", title="Optimistic", format="$,.0f")],
    )
    base_pt = alt.Chart(alt.Data(values=[{"base": base}])).mark_tick(
        thickness=3, size=26, color=PAPER,
    ).encode(x="base:Q", tooltip=[alt.Tooltip("base:Q", title="Base case", format="$,.0f")])
    layers = [span, base_pt]
    if reference is not None:
        ref = alt.Chart(alt.Data(values=[{"ref": reference}])).mark_point(
            shape="diamond", size=90, filled=True, color=GRAPHITE,
        ).encode(x="ref:Q",
                 tooltip=[alt.Tooltip("ref:Q", title="Reference price", format="$,.2f")])
        layers.append(ref)
    return _themed(alt.layer(*layers), height=120)


def fcf_projection(projection: list[dict]) -> alt.Chart:
    """Per-year free cash flow and its present value. Both are dollars → one
    axis, two series (fixed order FCF, PV) with a legend."""
    rows: list[dict] = []
    for r in projection:
        rows.append({"year": r["year"], "series": "Free cash flow", "value": r["fcf"]})
        rows.append({"year": r["year"], "series": "PV of FCF", "value": r["pv"]})
    chart = alt.Chart(alt.Data(values=rows)).mark_bar().encode(
        x=alt.X("year:O", title="Projection year"),
        xOffset="series:N",
        y=alt.Y("value:Q", title="Amount (USD)"),
        color=alt.Color("series:N", title=None,
                        scale=alt.Scale(domain=["Free cash flow", "PV of FCF"],
                                        range=CATEGORICAL[:2])),
        tooltip=[alt.Tooltip("year:O", title="Year"), "series:N",
                 alt.Tooltip("value:Q", title="Amount", format="$,.0f")],
    )
    return _themed(chart)


def ev_split(base_result: dict) -> alt.Chart:
    """Enterprise value = PV of explicit FCFs + PV of terminal value. A single
    stacked bar (two segments, fixed order) showing the terminal-vs-explicit mix."""
    rows = [
        {"part": "Explicit horizon", "value": base_result["pv_explicit"], "o": 0},
        {"part": "Terminal value", "value": base_result["pv_terminal"], "o": 1},
    ]
    chart = alt.Chart(alt.Data(values=rows)).mark_bar().encode(
        x=alt.X("value:Q", stack="normalize", title="Share of enterprise value",
                axis=alt.Axis(format="%")),
        color=alt.Color("part:N", title=None, sort=["Explicit horizon", "Terminal value"],
                        scale=alt.Scale(range=CATEGORICAL[:2])),
        order="o:Q",
        tooltip=["part:N", alt.Tooltip("value:Q", title="PV ($)", format="$,.0f")],
    )
    return _themed(chart, height=130)


def sensitivity_tornado(sensitivity: dict, *, base_per_share: float) -> alt.Chart:
    """How per-share value swings across each driver's sweep (WACC, growth). One
    bar per driver from its min→max outcome; a rule marks the base case."""
    rows: list[dict] = []
    labels = {"wacc": "WACC", "revenue_growth_shift": "Revenue growth"}
    for key, pts in (sensitivity or {}).items():
        vals = [ps for _, ps in pts] if pts else []
        if vals:
            rows.append({"driver": labels.get(key, key), "low": min(vals), "high": max(vals)})
    if not rows:
        rows = [{"driver": "(no sensitivity data)", "low": base_per_share, "high": base_per_share}]
    # Band-relative bars (no fixed pixel size, which overflows a compressed band
    # in a narrow column and makes the rows overlap) + generous band padding, and
    # a height that scales with the driver count so rows are always separated.
    bars = alt.Chart(alt.Data(values=rows)).mark_bar(color=LEDGER).encode(
        y=alt.Y("driver:N", title=None,
                scale=alt.Scale(paddingInner=0.45, paddingOuter=0.3)),
        x=alt.X("low:Q", title="Value per share ($)", scale=alt.Scale(zero=False)),
        x2="high:Q",
        tooltip=["driver:N", alt.Tooltip("low:Q", format="$,.0f"),
                 alt.Tooltip("high:Q", format="$,.0f")],
    )
    rule = alt.Chart(alt.Data(values=[{"base": base_per_share}])).mark_rule(
        color=GRAPHITE, strokeDash=[4, 3]).encode(x="base:Q")
    return _themed(alt.layer(bars, rule), height=72 + 54 * len(rows))


# --- disclosure / overview charts ------------------------------------------

def materiality_hist(materialities: list[float]) -> alt.Chart:
    """Distribution of finding materiality scores. Single-series magnitude."""
    rows = [{"m": m} for m in materialities if m is not None]
    # Tallest bar, over the same 10 bins the chart uses, so the y ticks span it.
    _bins: dict[int, int] = {}
    for r in rows:
        idx = min(int(float(r["m"]) * _HIST_BINS), _HIST_BINS - 1)
        _bins[idx] = _bins.get(idx, 0) + 1
    tallest = max(_bins.values(), default=1)
    chart = alt.Chart(alt.Data(values=rows or [{"m": 0}])).mark_bar(
        color=LEDGER).encode(
        x=alt.X("m:Q", bin=alt.Bin(maxbins=_HIST_BINS), title="Materiality (0–1)"),
        y=alt.Y("count():Q", axis=_count_axis("Findings", tallest)),
        tooltip=[alt.Tooltip("count():Q", title="Findings")],
    )
    return _themed(chart, height=200)


def form4_timeline(trades: list[dict]) -> alt.Chart:
    """Form 4 transactions over time, sized by shares, split buy vs. sell.
    Buy/sell/other are categories, not good/bad, so they take Okabe-Ito in
    fixed order rather than a severity hue. A sell is not a flagged point — the
    correlator's anomaly verdict is the flag — so ``redline`` stays out of it."""
    rows = []
    for t in trades:
        code = t.get("code")
        rows.append({
            "date": str(t.get("trade_date")),
            "shares": float(t.get("shares") or 0),
            "side": "Buy" if code == "P" else ("Sell" if code == "S" else "Other"),
            "insider": t.get("insider_name", ""),
        })
    chart = alt.Chart(alt.Data(values=rows or [{"date": "", "shares": 0, "side": "Other", "insider": ""}])
                      ).mark_circle(opacity=0.8).encode(
        x=alt.X("date:T", title=None),
        y=alt.Y("shares:Q", title="Shares"),
        size=alt.Size("shares:Q", legend=None),
        color=alt.Color("side:N", title=None,
                        scale=alt.Scale(domain=["Buy", "Sell", "Other"],
                                        range=CATEGORICAL[:3])),
        tooltip=["date:T", "side:N", alt.Tooltip("shares:Q", format=",.0f"), "insider:N"],
    )
    return _themed(chart, height=200)


def pipeline_funnel(stage_counts: list[tuple[str, int]]) -> alt.Chart:
    """Filings by pipeline stage (fetched → parsed → analyzed → flagged)."""
    rows = [{"stage": s, "count": c, "o": i} for i, (s, c) in enumerate(stage_counts)]
    chart = alt.Chart(alt.Data(values=rows)).mark_bar(color=LEDGER).encode(
        x=alt.X("count:Q", axis=_count_axis("Filings", max((c for _, c in stage_counts), default=1))),
        y=alt.Y("stage:N", title=None, sort=alt.SortField("o")),
        tooltip=["stage:N", alt.Tooltip("count:Q", title="Filings")],
    )
    return _themed(chart, height=160)


def watchlist_by_sector(rows: list[dict]) -> alt.Chart:
    """Watchlist company count by sector."""
    data = [{"sector": r.get("sector", "?")} for r in rows]
    chart = alt.Chart(alt.Data(values=data or [{"sector": "?"}])).mark_bar(
        color=LEDGER).encode(
        x=alt.X("count():Q", axis=_count_axis("Companies", _tallest_sector(data))),
        y=alt.Y("sector:N", title=None, sort="-x"),
        tooltip=["sector:N", alt.Tooltip("count():Q", title="Companies")],
    )
    return _themed(chart, height=160)


def chart_to_spec(chart: alt.Chart) -> dict[str, Any]:
    """Compile a chart to its Vega-Lite spec (used by tests to assert structure)."""
    return chart.to_dict()

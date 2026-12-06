"""Shared dashboard UI: pure Altair chart builders, markup builders, and tokens.

Every function here is **pure** — it takes plain data and returns an
``alt.Chart`` or a markup string. No Streamlit calls, no DB, no engine import —
so everything is unit-testable and safe to import into any dashboard/page
(Altair ships with Streamlit, so no new dependency).

Design: the interface behaves like an annotated document, not a dashboard. Six
palette values for the interface itself, plus Okabe-Ito for categorical chart
series; ``redline`` is reserved for flags and negative deltas and never used
decoratively. Prose and labels are Public Sans, numeric figures are IBM Plex
Mono with tabular figures so columns align. Single-series charts and continuous
encodings carry one hue, categorical series carry Okabe-Ito, and no chart draws
gridlines beyond a single baseline rule. Both dashboards consume these tokens;
neither defines a color, a type size, or a class name of its own.

The markup builders exist for that last clause. The apps still pass their output
to ``st.markdown(..., unsafe_allow_html=True)``, but every class name in the
vocabulary is *declared and emitted* here, which is what lets
:data:`OWNED_CLASSES` be checked mechanically — a CSS rule whose selector no app
ever produces renders nowhere, and a source grep cannot tell the difference.
"""
from __future__ import annotations

import math
from collections import Counter
from typing import Any, Literal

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

# Most tick labels a count axis may carry. Count axes state their ticks
# explicitly (see _count_axis), so without a cap the label list grows with the
# data and a 110-filing funnel renders 111 labels on a 700px axis.
_MAX_COUNT_TICKS = 8

# Content column cap. The reading column plus its margin rail sit inside this.
_CONTENT_MAX_PX = 1080

# Type scale. Two sizes, named once: the Altair chart config and the CSS block
# below both read these, so body text and chart labels cannot drift apart, and
# changing the scale is one edit rather than eight literals across two files.
_SIZE_BODY_PX = 13
_SIZE_TITLE_PX = 15

# d3's SI suffix writes billions as "G"; finance readers expect "B".
_BILLIONS_EXPR = "replace(datum.label, 'G', 'B')"

# Chart spacing, in px. Legend sits just above the plot; the title sits a little
# further off it so the heading reads as a label for the whole figure.
_LEGEND_OFFSET_PX = 8
_TITLE_OFFSET_PX = 10

# Every class name this design system owns — declared in page_css() below and
# emitted by the markup builders further down. scripts/ui_check.py asserts both
# halves: a class that is styled but never emitted is a rule that renders
# nowhere, which is exactly how the mono/tabular-nums treatment sat dead in this
# file while a source grep for "tabular-nums" reported it present. Streamlit's
# own selectors (.stMarkdown, .block-container, ...) are not ours and are not
# listed.
OWNED_CLASSES: frozenset[str] = frozenset({
    "figure", "severity-pill", "severity-major", "severity-notable",
    "severity-minor", "severity-routine", "topic-chip", "meta-row", "dim",
    "title-suffix",
})


def page_css() -> str:
    """Shared page CSS for both dashboards: the two typefaces, the type scale,
    the content max-width, and the annotation vocabulary.

    Kept here (a module both apps already import) rather than in a new module, so
    adding it needs no ``requirements.txt`` bump on Streamlit Cloud. Injected once
    at startup by each app.

    The apps do call ``st.markdown(..., unsafe_allow_html=True)`` elsewhere, but
    only on strings built by the markup helpers in this module — so this block and
    those helpers are the two ends of one vocabulary, and no app writes a class
    name or a hex value of its own.

    Numeric figures get ``tabular-nums`` so digits are fixed-width and columns
    line up. ``.figure`` is the hook for that and the only place the mono face is
    allowed. It is applied to *inline* figures only: ``st.dataframe`` renders a
    canvas-based grid that emits no table elements, so CSS cannot reach it (it
    right-aligns numeric columns natively instead).
    """
    return f"""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Public+Sans:wght@400;600&family=IBM+Plex+Mono:wght@400&display=swap');

  /* [class*="st-emotion-cache"] is load-bearing, not belt-and-braces. Streamlit
     nests a generated-class div *inside* .stMarkdown that re-declares
     font-family, so styling the wrapper alone loses: the rule applies, the
     inner div overrides it, and every paragraph falls back to the default face.
     This selector used to read [class*="css"], which matched when the generated
     classes were css-1a2b3c; they are st-emotion-cache-1a2b3c now, so it had
     silently stopped matching anything. The .figure rule below is later, so
     it still wins where it should.

     The :not() is required, not defensive. Streamlit draws its expander and
     sidebar-collapse arrows as Material Symbols *ligatures* — the span's text
     content is literally "keyboard_arrow_right" — so a font-family override on
     that span replaces the glyph with its own name in prose. Excluding the icon
     spans lets Streamlit's own rule apply and the ligature resolve. */
  html, body, .stMarkdown, .stDataFrame, .stMetric,
  [class*="st-emotion-cache"]:not([data-testid="stIconMaterial"]),
  [data-testid="stMetricValue"], [data-testid="stMetricLabel"] {{
    font-family: 'Public Sans', -apple-system, 'Segoe UI', sans-serif;
    color: {INK};
  }}
  /* Headings need their own rule: Streamlit styles the bare h1..h6 elements, so
     they beat anything inherited from the wrapper above and were the last thing
     still rendering in the default face. :is() here carries .stMarkdown's
     specificity, which is enough to win. */
  .stMarkdown :is(h1, h2, h3, h4, h5, h6) {{
    font-family: 'Public Sans', -apple-system, 'Segoe UI', sans-serif;
    color: {INK};
  }}
  /* Constrain the reading column; a full-bleed page has no measure. */
  .block-container {{
    max-width: {_CONTENT_MAX_PX}px;
    padding-top: 2.5rem;
  }}
  /* Prose measure: the column is wide for charts and tables, which is far too
     wide for a paragraph (about 115 characters at the full width). */
  .stMarkdown p {{ max-width: 70ch; }}
  /* Links on the palette, not Streamlit's default blue. */
  .stMarkdown a {{ color: {LEDGER}; text-decoration: underline; }}
  /* Inline figures only — never labels, headings or captions. Emitted by
     figure() below; st.dataframe draws to canvas and cannot be reached. */
  .figure {{
    font-family: 'IBM Plex Mono', ui-monospace, monospace;
    font-variant-numeric: tabular-nums;
  }}
  /* Annotations, not badges. Sentence case, no pill, no letter-spacing. */
  .severity-pill {{
    display: inline-block; border-radius: 0; padding: 0 0 0 8px;
    border-left: 3px solid {RULE}; margin-right: 10px;
    font-size: {_SIZE_BODY_PX}px; font-weight: 600; vertical-align: middle;
  }}
  .severity-major   {{ border-left-color: {REDLINE}; color: {REDLINE}; }}
  .severity-notable {{ border-left-color: {LEDGER}; color: {LEDGER}; }}
  .severity-minor   {{ border-left-color: {RULE}; color: {GRAPHITE}; }}
  .severity-routine {{ border-left-color: {RULE}; color: {GRAPHITE}; }}
  .topic-chip {{
    display: inline-block; border: 1px solid {RULE}; border-radius: 0;
    color: {GRAPHITE}; padding: 1px 8px; font-size: {_SIZE_BODY_PX}px;
    margin: 3px 4px 3px 0;
  }}
  .meta-row {{
    color: {GRAPHITE}; font-size: {_SIZE_BODY_PX}px; margin: 4px 0 6px;
  }}
  /* Inline secondary text. Exists so no app has to name a color inline. Color
     only: it sits inside body prose, chip rows and an h1 alike, so it must not
     impose a size. */
  .dim {{ color: {GRAPHITE}; }}
  /* The as-of suffix on the page title: secondary, and stepped down out of the
     h1's size so it reads as an annotation on the title rather than part of it. */
  .title-suffix {{
    color: {GRAPHITE}; font-size: {_SIZE_TITLE_PX}px; font-weight: 400;
  }}
  .meta-row strong {{ color: {INK}; font-weight: 600; }}
  hr {{ border-color: {RULE} !important; }}
</style>
"""


# --- markup builders -------------------------------------------------------
# Pure string builders. The apps hand the result to st.markdown with
# unsafe_allow_html; the class names live here so page_css() and the rendered
# page cannot disagree. See OWNED_CLASSES.

# Named so scripts/ui_check.py can assert each one is actually reached from an
# entrypoint. A builder nobody calls is the same defect as a rule nobody emits:
# vocabulary that exists in the source and on no page.
MARKUP_BUILDERS: tuple[str, ...] = (
    "figure", "severity_pill", "meta_row", "topic_chip", "dim", "title_suffix",
)


def figure(value: str | int | float) -> str:
    """Wrap a numeral so it renders in the mono face with tabular figures.

    Takes the number as well as a pre-formatted string: most call sites have a
    bare count, and making each one call ``str()`` first is noise that would
    also invite a stray ``f"{x:,.0f}"`` alongside the ones that need it.
    """
    return f'<span class="figure">{value}</span>'


def severity_pill(band: str, text: str) -> str:
    """A severity annotation: a left rule in the band's hue, then the label.

    ``band`` is matched case-insensitively against the four severity classes;
    an unrecognised band falls back to ``routine`` rather than emitting a class
    with no rule behind it.
    """
    key = band.strip().lower()
    if f"severity-{key}" not in OWNED_CLASSES:
        key = "routine"
    return f'<span class="severity-pill severity-{key}">{text}</span>'


def meta_row(text: str) -> str:
    """One line of secondary metadata in the margin rail."""
    return f'<div class="meta-row">{text}</div>'


def topic_chip(text: str) -> str:
    """A topic label: outlined, square, secondary."""
    return f'<span class="topic-chip">{text}</span>'


def dim(text: str) -> str:
    """Inline secondary text, so no app names a color inline."""
    return f'<span class="dim">{text}</span>'


def title_suffix(text: str) -> str:
    """The secondary as-of annotation that rides alongside a page title."""
    return f'<span class="title-suffix">{text}</span>'


def render_samples() -> str:
    """One invocation of every markup builder, concatenated.

    Exists for :func:`scripts.ui_check.check_owned_classes`, which needs the
    *rendered* markup rather than the source: ``severity_pill`` composes its
    class name from an argument, so no ``class="severity-major"`` literal
    appears anywhere in the tree and a grep for one finds nothing. Calling the
    builders is the only way to ask what classes actually reach a page.
    """
    return "".join([
        figure("1"),
        meta_row("x"),
        topic_chip("x"),
        dim("x"),
        title_suffix("x"),
        *(severity_pill(band, "x")
          for band in ("major", "notable", "minor", "routine")),
    ])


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
                         labelFont=_FONT, titleFont=_FONT,
                         labelFontSize=_SIZE_BODY_PX)
        .configure_axisX(grid=False, domain=True, domainColor=RULE, tickSize=0,
                         labelColor=GRAPHITE, titleColor=GRAPHITE,
                         labelFont=_MONO, titleFont=_FONT,
                         labelFontSize=_SIZE_BODY_PX)
        .configure_legend(labelFont=_FONT, titleFont=_FONT, orient="top",
                          labelColor=GRAPHITE, strokeColor=None, fillColor=None,
                          padding=0, offset=_LEGEND_OFFSET_PX,
                          labelFontSize=_SIZE_BODY_PX)
        .configure_title(font=_FONT, fontSize=_SIZE_TITLE_PX, fontWeight=600,
                         anchor="start", color=INK, offset=_TITLE_OFFSET_PX)
    )


def _tallest_sector(rows: list[dict]) -> int:
    """Largest per-sector company count, for the sector chart's tick range."""
    counts = Counter(str(r.get("sector", "?")) for r in rows)
    return max(counts.values(), default=1)


def _nice_step(top: int, max_ticks: int) -> int:
    """Smallest 1/2/5×10ⁿ step that covers ``top`` in at most ``max_ticks`` ticks.

    The 1/2/5 ladder is the standard one because those are the steps a reader can
    do arithmetic on in their head; 3s and 7s are technically valid and useless.
    """
    raw = top / max(max_ticks - 1, 1)
    if raw <= 1:
        return 1
    magnitude = 10 ** int(math.floor(math.log10(raw)))
    for multiple in (1, 2, 5):
        if raw <= multiple * magnitude:
            return multiple * magnitude
    return 10 * magnitude


def _count_axis(title: str, max_value: int) -> alt.Axis:
    """Axis for an integer-valued count, with the ticks stated explicitly.

    A small count domain otherwise renders fractional ticks: 4 sectors holding 2
    companies each gave ``0.0 0.1 ... 2.0``, which reads as a rate, not a tally.
    ``tickMinStep`` alone does not fix it — the renderer bundled with Streamlit
    ignores the hint and ``format="d"`` then rounds the sub-integer positions
    into *duplicate* labels (``1 1 2 2``), which is worse than the decimals.

    So the tick values are enumerated — but at a *step*, not one per integer. The
    step is what keeps the label count bounded as the data grows: the pipeline
    funnel plots every filing ever seen, so a per-integer axis degrades into an
    unreadable smear the moment the DB is more than a demo. Small domains still
    land on step 1, which is what fixed the original fractional-tick bug.

    ``max_value`` is the largest count the chart plots; the last tick is at or
    past it, and a floor of 1 keeps a single tick on an all-zero chart.
    """
    top = max(int(max_value), 1)
    step = _nice_step(top, _MAX_COUNT_TICKS)
    return alt.Axis(title=title, values=list(range(0, top + step, step)),
                    format="d", tickMinStep=1)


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
            shape="diamond", size=110, filled=True, color=GRAPHITE,
            stroke=PAPER, strokeWidth=2,
        ).encode(x="ref:Q",
                 tooltip=[alt.Tooltip("ref:Q", title="Reference price", format="$,.2f")])
        layers.append(ref)
    # Direct labels, as the docstring promises: the two ends of the range in the
    # chart's own text, and the base case above its tick.
    def _end_label(x: float, align: Literal["left", "right"], dx: int) -> alt.Chart:
        return alt.Chart(alt.Data(values=[{"x": x, "label": f"${x:,.0f}"}])).mark_text(
            baseline="middle", align=align, dx=dx, color=INK, fontSize=_SIZE_BODY_PX,
        ).encode(x="x:Q", text="label:N")

    ends = [_end_label(bear, "right", -6), _end_label(bull, "left", 6)]
    base_lbl = alt.Chart(alt.Data(values=[{"base": base, "label": f"${base:,.0f}"}])
                         ).mark_text(dy=-22, color=INK, fontSize=_SIZE_BODY_PX,
                                     fontWeight=600).encode(x="base:Q", text="label:N")
    layers += [*ends, base_lbl]
    return _themed(alt.layer(*layers), height=140)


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
        y=alt.Y("value:Q", title="Amount (USD)",
                axis=alt.Axis(format="$.2s", labelExpr=_BILLIONS_EXPR)),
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

def _tallest_bin(materialities: list[float]) -> int:
    """Upper bound on the tallest bar in :func:`materiality_hist`.

    Counts over ``_HIST_BINS`` equal-width buckets across ``[0, 1]``. That is not
    the binning Vega performs — ``maxbins`` caps the bin *count*, and Vega then
    picks a nice step from the data extent — so the two only have to agree in one
    direction. Over a materiality domain bounded to ``[0, 1]`` Vega can only
    choose a step at or below ``1 / _HIST_BINS``, and a narrower bucket can split
    a count but never merge two, so the real tallest bar is always ≤ this number.
    The axis therefore cannot clip; an over-estimate costs at most one spare tick.

    That guarantee is domain-specific. Widen materiality beyond ``[0, 1]`` and it
    no longer holds.
    """
    counts = Counter(
        min(int(float(m) * _HIST_BINS), _HIST_BINS - 1) for m in materialities
    )
    return max(counts.values(), default=1)


def materiality_hist(materialities: list[float]) -> alt.Chart:
    """Distribution of finding materiality scores. Single-series magnitude."""
    rows = [{"m": m} for m in materialities if m is not None]
    tallest = _tallest_bin([r["m"] for r in rows])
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

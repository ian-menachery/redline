"""Standing design + provenance check for the Redline dashboards.

Not a one-off migration script: this must keep passing after the design pass
ends, which is the point. It guards two different things.

**Provenance.** The contact-address patterns are permanent. SEC EDGAR fair
access requires a genuine contact, so a third-party or non-owner address must
not reappear anywhere in the tree — see ``AGENT_BRIEF.md`` section 5.1.

**Design tokens.** ``AGENT_BRIEF.md`` section 9 specifies the shared palette,
typefaces and table treatment. The agent implementing them cannot see the
rendered page, so the mechanically checkable subset is asserted here.

Run: ``python scripts/ui_check.py``. Exit 0 clean, 1 with findings on stderr.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from redline.config import find_addresses, is_documentation_domain

# Every path here is repo-relative, so anchor on the file rather than the process
# CWD. Run this from scripts/ with CWD-relative paths and the globs match
# nothing and the palette check passes vacuously — a silent clean on an
# unchecked tree, which is worse than a crash.
_REPO = Path(__file__).resolve().parents[1]

# Regex -> why it is banned. Reported verbatim, so keep the reasons terse.
FORBIDDEN: dict[str, str] = {
    r"#FF4B4B": "default Streamlit accent",
    r"Source Sans": "default Streamlit typeface",
    r"st\.success": "colored callout box",
    r"st\.info": "colored callout box",
    r"built with": "vanity footer",
}

# Contact addresses permitted anywhere in the repo (AGENT_BRIEF.md 5.1.1): the
# owner's, plus the GitHub noreply alias that git history is authored under.
OWNER_ADDRESSES = frozenset({
    "ianmenachery@gmail.com",
    "79431330+ian-menachery@users.noreply.github.com",
})

# Placeholders on RFC 2606 documentation domains are allowed anywhere: they can
# never be a real mailbox, so a doc example is fine and a real third-party
# address is not. Both halves of that judgment — what counts as an address, and
# whether its domain is reserved — live in redline.config, which needs the same
# two to reject an undeliverable EDGAR contact. One definition, two callers, so
# the contact guard and this scan cannot drift apart. Carrying a second regex
# here was the subtler bug: the scan found a candidate with one pattern and the
# guard re-parsed it with another, and tightening either desynced them silently.

# Escape hatch for the handful of lines that must spell out a deliverable-looking
# address to test the guard that rejects them. Deliberately per *line*, not per
# file: a file-level exclusion list silently covers everything else in the file,
# which is how a real address hid in the tree in the first place.
_ALLOW_MARKER = "ui-check: allow-address"

# Every hex value the design surface is allowed to contain. The first seven are
# the interface palette (the six section 9 values plus the theme's
# secondaryBackgroundColor); the rest are Okabe-Ito, which categorical chart
# series use because one hue cannot separate three categories without making a
# reader infer identity from position.
_INTERFACE = {
    "#F7F8F7",  # paper
    "#F0F2F1",  # secondaryBackgroundColor
    "#16191C",  # ink
    "#5A6169",  # graphite
    "#DDE1E0",  # rule
    "#B4232A",  # redline
    "#2C5A63",  # ledger
}
_OKABE_ITO = {
    "#E69F00", "#56B4E9", "#009E73", "#F0E442",
    "#0072B2", "#D55E00", "#CC79A7", "#000000",
}
PALETTE: frozenset[str] = frozenset(_INTERFACE | _OKABE_ITO)

# Selectors Streamlit owns, not us. page_css() has to reach some of its internals
# (the generated-class wrappers, the block container) to set the typeface and the
# measure; those are not design vocabulary and are exempt from the
# declared-and-emitted rule in check_owned_classes.
STREAMLIT_SELECTORS: frozenset[str] = frozenset({"block-container"})

DASHBOARD = _REPO / "src" / "redline" / "dashboard"
THEME = _REPO / ".streamlit" / "config.toml"
ENTRYPOINTS: tuple[str, ...] = ("app.py", "valuation_app.py")
SHARED_UI = "ui.py"

TEXT_SUFFIXES = frozenset({".py", ".md", ".toml", ".yaml", ".yml", ".txt", ".cfg"})

# Owner decision, deliberately unset: the brief's guardrail 8 forbids the agent
# inventing a taste threshold. app.py currently has four expander sites and
# valuation_app.py one. Set an int here to activate the check.
MAX_EXPANDERS_PER_APP: int | None = None


def _tracked_text_files() -> list[str]:
    """Repo-relative paths of every git-tracked text file.

    No exclusions. The contact scan is the only caller and no file gets to hold a
    non-owner address, including the brief and this script.
    """
    out = subprocess.run(
        ["git", "ls-files"], cwd=_REPO, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    return [p for p in out if Path(p).suffix.lower() in TEXT_SUFFIXES]


def _design_surface() -> list[Path]:
    """The files the design rules govern: the dashboard package plus the theme.

    Scoped deliberately. These are rules about rendered UI, so applying them to
    the whole tree turns ordinary prose into a build failure — "built with a
    three-stage filter" in a README is not a vanity footer, and a test asserting
    the apps never call ``st.info`` would trip the ban by naming it.
    """
    # rglob, not glob: the standard Streamlit multipage layout puts views in a
    # pages/ subdirectory, and a non-recursive glob would exempt every one of
    # them from the palette and forbidden-token checks while still printing
    # "clean" — the silent pass on an unchecked tree this module opens by
    # warning about.
    return sorted(DASHBOARD.rglob("*.py")) + [THEME]


def check_forbidden() -> list[str]:
    """Every banned token, scanned over the design surface."""
    findings: list[str] = []
    for path in _design_surface():
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for pattern, reason in FORBIDDEN.items():
            if re.search(pattern, text, re.IGNORECASE):
                findings.append(f"{path.name}: {reason} ({pattern})")
    return findings


def check_entrypoints() -> list[str]:
    """Per-app layout checks. Both apps get the same treatment, so the checks
    loop and every finding carries its filename."""
    findings: list[str] = []
    for name in ENTRYPOINTS:
        path = DASHBOARD / name
        if not path.exists():
            findings.append(f"{name}: entrypoint missing at {path}")
            continue
        text = path.read_text(encoding="utf-8")

        # Wide layout is only allowed alongside the shared CSS block, which is
        # what carries the content max-width. Wide with no constraint is the
        # full-bleed tell.
        if 'layout="wide"' in text and "page_css()" not in text:
            findings.append(
                f"{name}: layout=\"wide\" without the shared CSS block "
                "(no content max-width)"
            )

        # Plotly's default colorway and gridlines are banned; an explicit
        # template is the only acceptable form.
        if "plotly" in text and "template=" not in text:
            findings.append(f"{name}: plotly without an explicit template")

        expanders = len(re.findall(r"\.expander\(", text))
        if MAX_EXPANDERS_PER_APP is None:
            print(
                f"note: {name} has {expanders} expander site(s); "
                "MAX_EXPANDERS_PER_APP is unset (owner decision)",
                file=sys.stderr,
            )
        elif expanders > MAX_EXPANDERS_PER_APP:
            findings.append(
                f"{name}: {expanders} expander sites exceeds "
                f"MAX_EXPANDERS_PER_APP={MAX_EXPANDERS_PER_APP}"
            )
    return findings


def check_contacts() -> list[str]:
    """Any contact address that is not the owner's is a finding.

    Stated as an allowlist, not a blocklist of specific names. The earlier form
    hardcoded a third party's surname and university domain as regexes, which
    meant this file published the very address it existed to remove — and it was
    tracked and public. An allowlist names nobody and catches strictly more:
    any future non-owner address trips it, not just the two known ones.

    Scans every tracked text file with no exclusions. Placeholders are allowed
    only on RFC 2606 reserved domains, which cannot resolve to a real mailbox —
    so a doc example is fine and a real third-party address is not. That test
    matches on the *domain*, not the raw string: a domain that merely ends with a
    reserved one is a perfectly deliverable domain, and waving it through would
    reopen the hole this check exists to close.

    Reported per line, so a finding points at the line to fix and a line may opt
    out with the marker (see :data:`_ALLOW_MARKER`).
    """
    findings: list[str] = []
    for rel in _tracked_text_files():
        try:
            text = (_REPO / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            if _ALLOW_MARKER in line:
                continue
            for found in sorted(set(find_addresses(line))):
                if found.lower() in OWNER_ADDRESSES:
                    continue
                if is_documentation_domain(found):
                    continue
                findings.append(
                    f"{rel}:{lineno}: non-owner contact address {found!r}"
                )
    return findings


def check_palette() -> list[str]:
    """No hex value outside :data:`PALETTE` may appear in the design surface.

    This is what keeps "no app defines its own colors" true over time: a stray
    literal in an app file is a finding, not a style preference.
    """
    findings: list[str] = []
    for path in _design_surface():
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for value in set(re.findall(r"#[0-9A-Fa-f]{6}", text)):
            if value.upper() not in PALETTE:
                findings.append(
                    f"{path.name}: {value} is outside the sanctioned palette"
                )
    return findings


def check_shared_ui() -> list[str]:
    """Checks that belong to ``ui.py`` alone.

    Both apps render figures through the shared builders, so a per-entrypoint
    tabular-nums check would false-fail on files that never declare the rule.
    """
    findings: list[str] = []
    path = DASHBOARD / SHARED_UI
    if not path.exists():
        return [f"{SHARED_UI}: shared UI module missing at {path}"]
    text = path.read_text(encoding="utf-8")
    if "tabular-nums" not in text:
        findings.append(
            f"{SHARED_UI}: no font-variant-numeric: tabular-nums "
            "(numeric columns will not align)"
        )
    if "max-width" not in text:
        findings.append(f"{SHARED_UI}: no content max-width constraint")
    return findings + check_owned_classes()


def check_owned_classes() -> list[str]:
    """Every class the design system owns is both styled and emitted.

    The grep above is necessary and nowhere near sufficient, and this is the
    check that says so. ``tabular-nums`` was present in ``ui.py`` for the whole
    design pass while the rule carrying it selected ``.figure`` and
    ``.stDataFrame td`` -- a class no app emitted and a table element Streamlit
    draws to canvas and therefore never renders. The token was in the source,
    the treatment was on no page, and a source grep cannot tell those apart.

    Three assertions against :data:`redline.dashboard.ui.OWNED_CLASSES`. Every
    owned class must have a rule behind it, and must appear in the *rendered*
    output of the markup builders -- rendered, not grepped, because
    ``severity_pill`` composes its class from an argument, so no
    ``class="severity-major"`` literal exists anywhere in the tree to find. The
    third runs the other way: a class styled here but not declared owned is
    vocabulary nobody registered, which is how the first dead rule got in.

    Then the reach check, which is the same question one level up: a builder no
    entrypoint calls puts its class on no page either.
    """
    from redline.dashboard import ui

    findings: list[str] = []
    css = ui.page_css()
    emitted = ui.render_samples()

    for name in sorted(ui.OWNED_CLASSES):
        if not re.search(rf"\.{re.escape(name)}\s*[,{{]", css):
            findings.append(
                f"{SHARED_UI}: .{name} is declared owned but has no CSS rule"
            )
        if not re.search(rf'class="[^"]*\b{re.escape(name)}\b', emitted):
            findings.append(
                f"{SHARED_UI}: .{name} is styled but no builder emits it "
                "(the rule renders nowhere)"
            )

    styled = {m.group(1) for m in re.finditer(r"\.([a-z][a-z0-9-]*)\s*[,{]", css)}
    for name in sorted(styled - ui.OWNED_CLASSES - STREAMLIT_SELECTORS):
        findings.append(
            f"{SHARED_UI}: .{name} is styled but not in OWNED_CLASSES "
            "(unregistered vocabulary)"
        )

    apps = "\n".join(
        (DASHBOARD / name).read_text(encoding="utf-8")
        for name in ENTRYPOINTS if (DASHBOARD / name).exists()
    )
    for builder in ui.MARKUP_BUILDERS:
        if f"ui.{builder}(" not in apps:
            findings.append(
                f"{SHARED_UI}: ui.{builder}() is not called by any entrypoint"
            )
    return findings


def main() -> int:
    """Run every check; return a process exit code."""
    findings = (
        check_forbidden() + check_contacts() + check_palette()
        + check_entrypoints() + check_shared_ui()
    )
    if not findings:
        print("ui_check: clean")
        return 0
    print(f"ui_check: {len(findings)} finding(s)", file=sys.stderr)
    for f in findings:
        print(f"  {f}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())

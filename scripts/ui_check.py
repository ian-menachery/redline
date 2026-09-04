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

import pathlib
import re
import subprocess
import sys
from pathlib import Path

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

# RFC 2606 reserves these for documentation; they can never be a real mailbox,
# which is why placeholders and test fixtures are allowed to use them. Anything
# outside this set and OWNER_ADDRESSES is a finding.
_RESERVED_DOMAINS = ("example.com", "example.org", "example.net",
                     "example.edu", ".invalid", ".test", ".localhost")

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# These necessarily name the banned tokens: the brief specifies them, this script
# encodes them, and STATE.md logs the decision about them (section 5.1.4 requires
# recording which commits carry the address). Excluding the three is not a
# loophole — none is shipped UI, and any other file naming a token is a real
# finding. The log has to be able to name what it is logging.
EXCLUDED: frozenset[str] = frozenset({
    "AGENT_BRIEF.md",
    "STATE.md",
    "scripts/ui_check.py",
})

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

DASHBOARD = Path("src/redline/dashboard")
ENTRYPOINTS: tuple[str, ...] = ("app.py", "valuation_app.py")
SHARED_UI = "ui.py"

TEXT_SUFFIXES = frozenset({".py", ".md", ".toml", ".yaml", ".yml", ".txt", ".cfg"})

# Owner decision, deliberately unset: the brief's guardrail 8 forbids the agent
# inventing a taste threshold. app.py currently has four expander sites and
# valuation_app.py one. Set an int here to activate the check.
MAX_EXPANDERS_PER_APP: int | None = None


def _tracked_text_files(*, apply_exclusions: bool = True) -> list[str]:
    """Repo-relative paths of git-tracked text files.

    ``apply_exclusions`` drops the files that necessarily name the banned design
    tokens. The contact scan passes ``False``: no file is allowed a non-owner
    address, including the brief and this script.
    """
    out = subprocess.run(
        ["git", "ls-files"], capture_output=True, text=True, check=True
    ).stdout.splitlines()
    return [
        p for p in out
        if (not apply_exclusions or p not in EXCLUDED)
        and Path(p).suffix.lower() in TEXT_SUFFIXES
    ]


def check_forbidden() -> list[str]:
    """Every banned token, scanned over the whole tracked tree."""
    findings: list[str] = []
    for path in _tracked_text_files():
        try:
            text = Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for pattern, reason in FORBIDDEN.items():
            if re.search(pattern, text, re.IGNORECASE):
                findings.append(f"{path}: {reason} ({pattern})")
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
    so a doc example is fine and a real third-party address is not.
    """
    findings: list[str] = []
    for path in _tracked_text_files(apply_exclusions=False):
        try:
            text = pathlib.Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for found in sorted(set(_EMAIL.findall(text))):
            low = found.lower()
            if low in OWNER_ADDRESSES:
                continue
            if any(low.endswith(d) for d in _RESERVED_DOMAINS):
                continue
            findings.append(f"{path}: non-owner contact address {found!r}")
    return findings


def check_palette() -> list[str]:
    """No hex value outside :data:`PALETTE` may appear in the design surface.

    This is what keeps "no app defines its own colors" true over time: a stray
    literal in an app file is a finding, not a style preference.
    """
    findings: list[str] = []
    targets = sorted(DASHBOARD.glob("*.py")) + [Path(".streamlit/config.toml")]
    for path in targets:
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

"""Capture the two dashboards as committed screenshots.

Run from the isolated tooling env, not the project env::

    .tools/shot/Scripts/python scripts/shoot.py

**Why a separate env.** Playwright is a screenshot dependency, not a project
dependency. It lives in ``.tools/shot`` (gitignored) and must never appear in
``requirements.txt`` or ``pyproject.toml`` — nothing the package or the test
suite imports may depend on it.

**Why not headless Chrome's ``--screenshot``.** That fires on the load event, and
``--virtual-time-budget`` advances virtual time straight past the websocket
handshake Streamlit needs before it renders anything. Two attempts that way
produced an unhydrated skeleton and then a blank frame. Streamlit also holds a
persistent websocket, so ``networkidle`` never fires and waiting on it hangs.
The only reliable signal is a *rendered element*, so this waits on the app
container, then on an app-specific content selector, then settles.

Every capture is validated for content before it is written to ``docs/``: a blank
page passes a file-size check but fails on luminance spread and colour count.
"""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageStat
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

# Paths are repo-relative; anchor them on this file so the script works from any
# working directory rather than only from the repo root.
_REPO = Path(__file__).resolve().parents[1]

# Blank-frame thresholds. A flat paper-coloured frame lands near zero on both.
_MIN_STDDEV = 12.0
_MIN_COLORS = 50

_VIEWPORT = {"width": 1440, "height": 900}
_SCALE = 2
_SETTLE_SECONDS = 3.0
_MAX_ATTEMPTS = 3
_SERVER_TIMEOUT = 60


@dataclass(frozen=True)
class Target:
    """One dashboard to capture."""

    script: str
    port: int
    out: Path
    #: An app-specific selector proving real content rendered, not just chrome.
    content_selector: str
    label: str
    #: Selectors clicked in order once content has rendered (open a tab, expand a card).
    clicks: tuple[str, ...] = ()
    #: Selector scrolled to the top of the frame after the clicks, if any.
    scroll_to: str | None = None


TARGETS = (
    Target(
        script="src/redline/dashboard/app.py",
        port=8501,
        out=Path("docs/dashboard.png"),
        # Severity annotations only exist once findings have rendered.
        content_selector="span.severity-pill",
        label="disclosure monitor",
        # Open the first finding so the frame shows the before/after, not a
        # collapsed card, then bring that finding to the top.
        clicks=('summary:has-text("Show details")',),
        scroll_to="span.severity-pill",
    ),
    Target(
        script="src/redline/dashboard/valuation_app.py",
        port=8502,
        out=Path("docs/valuation_dashboard.png"),
        # The Overview page's sector chart; Altair renders into this testid.
        content_selector='[data-testid="stVegaLiteChart"]',
        label="valuation dashboard",
        # The Overview chart (every sector bar equal) says nothing; the
        # Valuations page carries the bear/base/bull ranges.
        clicks=('a:has-text("Valuations")',),
    ),
)


def _runner_python() -> str:
    """Interpreter used to launch the apps.

    This process runs in the Playwright env, which deliberately has no Streamlit,
    so the servers need the project env instead.
    """
    override = os.environ.get("REDLINE_PY")
    if override:
        return override
    candidates = [_REPO / ".venv/Scripts/python.exe", _REPO / ".venv/bin/python"]
    for c in candidates:
        if c.exists():
            return str(c)
    raise SystemExit(
        "No project interpreter found. Set REDLINE_PY to a python that has "
        "streamlit and the redline package installed."
    )


def _port_is_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def _require_free_port(target: Target) -> None:
    """Refuse to start if something already holds the port.

    The failure this prevents is silent and publishes a lie. ``--server.port`` is
    explicit, so a second Streamlit does not pick another port -- it errors, and
    its output goes to DEVNULL. A probe that only asks "is anything listening"
    then connects to the *stale* server from a previous run, the capture
    succeeds against the previous revision of the app, the blank-frame
    validation passes because it is a real page, and a stale frame is copied
    over ``docs/`` as evidence of the current one.
    """
    if _port_is_open(target.port):
        raise SystemExit(
            f"Port {target.port} is already in use, so {target.label} would be "
            "captured from whatever is already running there — most likely a "
            "Streamlit this script left behind on an earlier run. Stop it and "
            "retry rather than publishing a stale frame."
        )


def _wait_for_port(
    port: int, proc: subprocess.Popen[bytes], timeout: int = _SERVER_TIMEOUT
) -> None:
    """Wait for the server to bind, failing fast if it dies instead.

    Takes the handle as well as the port: the child's output is on DEVNULL, so
    without checking ``poll()`` a server that exits immediately is
    indistinguishable from one that is slow to start, and the script blocks for
    the full timeout before reporting nothing useful.
    """
    deadline = time.time() + timeout
    while time.time() < deadline:
        code = proc.poll()
        if code is not None:
            raise SystemExit(
                f"Streamlit exited with code {code} before binding port {port}. "
                "Its output is suppressed; re-run the same command by hand "
                "without --server.headless to see why."
            )
        if _port_is_open(port):
            return
        time.sleep(0.5)
    raise SystemExit(f"Streamlit did not open port {port} within {timeout}s")


def _launch(target: Target, python: str) -> subprocess.Popen[bytes]:
    """Start one app and return immediately.

    Deliberately does *not* wait for the port. Waiting here means a server that
    never binds raises before the caller holds the handle, so the child survives
    the script and keeps the port — and the next run fails the same way, with
    stdout and stderr on DEVNULL hiding why. The caller waits, inside the
    try/finally that already terminates the process.
    """
    return subprocess.Popen(
        [python, "-m", "streamlit", "run", str(_REPO / target.script),
         "--server.headless", "true", "--server.port", str(target.port),
         "--server.fileWatcherType", "none",
         "--browser.gatherUsageStats", "false"],
        cwd=_REPO, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def _validate(path: Path) -> tuple[bool, float, int]:
    """Return ``(ok, stddev, distinct_colors)`` for a captured frame."""
    with Image.open(path) as img:
        stddev = ImageStat.Stat(img.convert("L")).stddev[0]
        colors = img.convert("RGB").getcolors(maxcolors=1 << 18)
        distinct = len(colors) if colors else (1 << 18)
    return (stddev > _MIN_STDDEV and distinct > _MIN_COLORS), stddev, distinct


def _capture(target: Target, *, embed: bool, tmp: Path) -> tuple[Path, float, int]:
    """Screenshot one target, retrying on a blank frame or a missing selector.

    Both failure modes stay inside the loop. A ``wait_for_selector`` timeout is
    not exceptional here: the content selector proves *real content* rendered, so
    it legitimately never appears when the DB has nothing to show — an empty
    ``flagged_events`` sends the disclosure app down its "no findings" branch and
    no severity pill is ever drawn. Letting that escape gave a 60s hang and a raw
    traceback instead of the curated message below.
    """
    url = f"http://localhost:{target.port}/" + ("?embed=true" if embed else "")
    reason = "no attempt completed"
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for attempt in range(1, _MAX_ATTEMPTS + 1):
                page = browser.new_page(
                    viewport=_VIEWPORT, device_scale_factor=_SCALE,
                    color_scheme="light",
                )
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=60_000)
                    page.wait_for_selector('[data-testid="stAppViewContainer"]',
                                           state="visible", timeout=60_000)
                    page.wait_for_selector(target.content_selector,
                                           state="visible", timeout=60_000)
                    # Wait for the webfont, then force one re-layout. Vega sizes
                    # an axis gutter from measured label widths, and the page CSS
                    # @imports Public Sans asynchronously — measure before it
                    # lands and the gutter is cut for a fallback face, clipping
                    # the longest label ("healthcare") once the real one paints.
                    # Charts re-render on container resize, so nudging the
                    # viewport re-measures against the font that is actually up.
                    page.evaluate("document.fonts.ready")
                    page.set_viewport_size(
                        {"width": _VIEWPORT["width"] - 1,
                         "height": _VIEWPORT["height"]})
                    page.set_viewport_size(_VIEWPORT)
                    time.sleep(_SETTLE_SECONDS * attempt)
                    for selector in target.clicks:
                        page.locator(selector).first.click(timeout=30_000)
                        time.sleep(_SETTLE_SECONDS * attempt)
                    if target.scroll_to:
                        page.locator(target.scroll_to).first.evaluate(
                            "e => e.scrollIntoView({block: 'start'})")
                        # Leave a margin so the card's top edge is not cropped.
                        page.evaluate(
                            "document.querySelector('[data-testid=\"stMain\"]')"
                            ".scrollBy(0, -20)")
                        time.sleep(1)
                    shot = tmp / f"{target.out.stem}_a{attempt}.png"
                    page.screenshot(path=str(shot), full_page=False)
                except PlaywrightTimeout:
                    reason = (f"content selector {target.content_selector!r} "
                              "never became visible")
                    print(f"  attempt {attempt}: {reason} -> TIMEOUT")
                    continue
                finally:
                    page.close()
                ok, stddev, distinct = _validate(shot)
                reason = f"blank frame (stddev {stddev:.1f}, {distinct} colors)"
                print(f"  attempt {attempt}: stddev {stddev:.1f}, "
                      f"{distinct} colors -> {'OK' if ok else 'BLANK'}")
                if ok:
                    return shot, stddev, distinct
        finally:
            browser.close()
    raise SystemExit(
        f"{target.label}: no usable screenshot after {_MAX_ATTEMPTS} attempts "
        f"— {reason}. Nothing written to docs/."
    )


def main() -> int:
    """Capture every target, validate, then publish into ``docs/``."""
    python = _runner_python()
    embed = os.environ.get("REDLINE_SHOT_EMBED", "1") != "0"
    print(f"runner: {python}\nembed:  {embed}")
    tmp = Path(tempfile.mkdtemp(prefix="redline-shot-"))
    try:
        for target in TARGETS:
            print(f"\n{target.label} ({target.script})")
            _require_free_port(target)
            proc = _launch(target, python)
            try:
                # Inside the try: a server that never binds must still be reaped.
                _wait_for_port(target.port, proc)
                shot, stddev, distinct = _capture(target, embed=embed, tmp=tmp)
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    proc.kill()
            out = _REPO / target.out
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(shot, out)
            size = out.stat().st_size
            print(f"  wrote {out} ({size:,} bytes, stddev {stddev:.1f}, "
                  f"{distinct} colors)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

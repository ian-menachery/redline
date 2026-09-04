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
from playwright.sync_api import sync_playwright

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


TARGETS = (
    Target(
        script="src/redline/dashboard/app.py",
        port=8501,
        out=Path("docs/dashboard.png"),
        # Severity annotations only exist once findings have rendered.
        content_selector="span.severity-pill",
        label="disclosure monitor",
    ),
    Target(
        script="src/redline/dashboard/valuation_app.py",
        port=8502,
        out=Path("docs/valuation_dashboard.png"),
        # The Overview page's sector chart; Altair renders into this testid.
        content_selector='[data-testid="stVegaLiteChart"]',
        label="valuation dashboard",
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
    candidates = [Path(".venv/Scripts/python.exe"), Path(".venv/bin/python")]
    for c in candidates:
        if c.exists():
            return str(c)
    raise SystemExit(
        "No project interpreter found. Set REDLINE_PY to a python that has "
        "streamlit and the redline package installed."
    )


def _wait_for_port(port: int, timeout: int = _SERVER_TIMEOUT) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket() as s:
            s.settimeout(1)
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.5)
    raise SystemExit(f"Streamlit did not open port {port} within {timeout}s")


def _launch(target: Target, python: str) -> subprocess.Popen[bytes]:
    proc = subprocess.Popen(
        [python, "-m", "streamlit", "run", target.script,
         "--server.headless", "true", "--server.port", str(target.port),
         "--server.fileWatcherType", "none",
         "--browser.gatherUsageStats", "false"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    _wait_for_port(target.port)
    return proc


def _validate(path: Path) -> tuple[bool, float, int]:
    """Return ``(ok, stddev, distinct_colors)`` for a captured frame."""
    with Image.open(path) as img:
        stddev = ImageStat.Stat(img.convert("L")).stddev[0]
        colors = img.convert("RGB").getcolors(maxcolors=1 << 18)
        distinct = len(colors) if colors else (1 << 18)
    return (stddev > _MIN_STDDEV and distinct > _MIN_COLORS), stddev, distinct


def _capture(target: Target, *, embed: bool, tmp: Path) -> tuple[Path, float, int]:
    """Screenshot one target, retrying with a longer settle on a blank frame."""
    url = f"http://localhost:{target.port}/" + ("?embed=true" if embed else "")
    last: tuple[float, int] = (0.0, 0)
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
                    time.sleep(_SETTLE_SECONDS * attempt)
                    shot = tmp / f"{target.out.stem}_a{attempt}.png"
                    page.screenshot(path=str(shot), full_page=False)
                finally:
                    page.close()
                ok, stddev, distinct = _validate(shot)
                last = (stddev, distinct)
                print(f"  attempt {attempt}: stddev {stddev:.1f}, "
                      f"{distinct} colors -> {'OK' if ok else 'BLANK'}")
                if ok:
                    return shot, stddev, distinct
        finally:
            browser.close()
    raise SystemExit(
        f"{target.label}: blank screenshot after {_MAX_ATTEMPTS} attempts "
        f"(stddev {last[0]:.1f}, {last[1]} colors). Nothing written to docs/."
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
            proc = _launch(target, python)
            try:
                shot, stddev, distinct = _capture(target, embed=embed, tmp=tmp)
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    proc.kill()
            target.out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(shot, target.out)
            size = target.out.stat().st_size
            print(f"  wrote {target.out} ({size:,} bytes, stddev {stddev:.1f}, "
                  f"{distinct} colors)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

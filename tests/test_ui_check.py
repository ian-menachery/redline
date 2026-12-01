"""The standing design + provenance check has to actually run somewhere.

``scripts/ui_check.py`` documents itself as a check that "must keep passing after
the design pass ends", but nothing executed it: CI runs ruff, mypy and pytest
only. A guard that depends on someone remembering to type a command is not a
guard — the first stray hex value in a dashboard file or non-owner address in a
doc would land on master unnoticed, which is exactly the leak the address-purge
commits were cleaning up.

So pytest carries it. Each check is asserted separately rather than through
``main()``, because a failure should name the rule that broke, not an exit code.
"""
from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

_REPO = Path(__file__).resolve().parents[1]
_SCRIPT = _REPO / "scripts" / "ui_check.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("redline_ui_check", _SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def ui_check() -> ModuleType:
    return _load()


@pytest.mark.parametrize("check", [
    "check_forbidden",
    "check_contacts",
    "check_palette",
    "check_entrypoints",
    "check_shared_ui",
])
def test_design_check_is_clean(ui_check: ModuleType, check: str) -> None:
    if check == "check_contacts" and not shutil.which("git"):
        pytest.skip("check_contacts walks the tree via `git ls-files`")
    findings = getattr(ui_check, check)()
    assert findings == [], "\n".join(findings)


def test_contact_scan_rejects_a_lookalike_domain(ui_check: ModuleType) -> None:
    # The allowlist used to compare the whole address with str.endswith, so any
    # domain ending in a reserved one — notexample.com, myexample.org — was
    # waved through. Matching is on the domain now; this pins that.
    assert not ui_check.is_documentation_domain("leak@notexample.com")  # ui-check: allow-address
    assert ui_check.is_documentation_domain("fine@example.com")


def test_checks_do_not_depend_on_the_working_directory() -> None:
    # Every path in the script is repo-relative. Run from a subdirectory with
    # CWD-relative paths and the globs match nothing, so the palette check passes
    # vacuously — a silent clean on an unchecked tree.
    result = subprocess.run(
        [sys.executable, str(_SCRIPT)],
        cwd=_REPO / "scripts", capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr


# ---- the guards have to actually fail ------------------------------------
# A check that only ever runs against a clean tree proves nothing: the design
# pass shipped two of those (a grep for a CSS token, and a glob that silently
# skipped a subdirectory). Each of these breaks the invariant on purpose and
# asserts the check notices.


def test_design_surface_descends_into_subdirectories(ui_check: ModuleType, tmp_path):
    """The conventional Streamlit multipage layout is a pages/ subdirectory.

    A non-recursive glob exempts every view in it from the palette and
    forbidden-token checks while still printing "clean" — worse than a crash.
    """
    pages = ui_check.DASHBOARD / "pages"
    stray = pages / "_ui_check_probe.py"
    pages.mkdir(exist_ok=True)
    stray.write_text('ACCENT = "#123456"\n', encoding="utf-8")
    try:
        assert stray in ui_check._design_surface()
        findings = ui_check.check_palette()
        assert any("#123456" in f for f in findings), findings
    finally:
        stray.unlink()
        if not any(pages.iterdir()):
            pages.rmdir()


def test_owned_class_with_no_rule_is_caught(ui_check: ModuleType, monkeypatch):
    from redline.dashboard import ui

    monkeypatch.setattr(ui, "OWNED_CLASSES", ui.OWNED_CLASSES | {"ghost-class"})
    findings = ui_check.check_owned_classes()
    assert any("ghost-class" in f and "no CSS rule" in f for f in findings), findings


def test_styled_class_that_nothing_emits_is_caught(ui_check: ModuleType, monkeypatch):
    """The exact shape of the bug this check was written for.

    ``.figure`` carried the mono/tabular-nums treatment for the whole design
    pass while no app emitted the class, and a source grep for "tabular-nums"
    reported it present the entire time.
    """
    from redline.dashboard import ui

    monkeypatch.setattr(
        ui, "page_css",
        lambda: "<style>\n  .dead-rule { font-variant-numeric: tabular-nums; }\n</style>\n",
    )
    monkeypatch.setattr(ui, "OWNED_CLASSES", frozenset({"dead-rule"}))
    findings = ui_check.check_owned_classes()
    assert any("dead-rule" in f and "renders nowhere" in f for f in findings), findings


def test_unregistered_vocabulary_is_caught(ui_check: ModuleType, monkeypatch):
    from redline.dashboard import ui

    monkeypatch.setattr(
        ui, "page_css",
        lambda: "<style>\n  .rogue-chip { color: red; }\n</style>\n",
    )
    findings = ui_check.check_owned_classes()
    assert any("rogue-chip" in f and "OWNED_CLASSES" in f for f in findings), findings


def test_an_uncalled_builder_is_caught(ui_check: ModuleType, monkeypatch):
    from redline.dashboard import ui

    monkeypatch.setattr(ui, "MARKUP_BUILDERS", (*ui.MARKUP_BUILDERS, "orphan"))
    findings = ui_check.check_owned_classes()
    assert any("ui.orphan()" in f for f in findings), findings


def test_contact_scan_catches_a_second_address_on_a_line(ui_check: ModuleType):
    """Not just the leading one. A line holding the owner's address followed by
    a third party's used to pass on the strength of the first match."""
    line = "owner ianmenachery@gmail.com, vendor leak@notexample.com"  # ui-check: allow-address
    found = [
        a for a in ui_check.find_addresses(line)
        if a.lower() not in ui_check.OWNER_ADDRESSES
    ]
    assert found == ["leak@notexample.com"]  # ui-check: allow-address

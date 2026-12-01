"""Tests for the settings loader (``redline.config``).

Focus is the EDGAR contact guard: SEC fair access requires a genuine contact, so
the loader resolves ``REDLINE_EDGAR_UA`` over the settings value and
``require_edgar_contact`` refuses a malformed or undeliverable one at the
``edgar.set_identity`` call sites, before any request goes out.

Loading and validating are deliberately separate. A config built directly --
in a test, a fixture, a replay path -- never passes through ``from_toml``, so a
guard living there would not see it; and the read-only dashboards load a config
without ever contacting EDGAR, so failing them for this policy would take a page
down over a rule it does not exercise. The tests below assert both halves.

The fixtures use the owner's own address rather than a documentation one for two
reasons: the guard now rejects RFC 2606 domains, and ``scripts/ui_check.py``
treats any other contact address anywhere in the tree as a finding.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from redline.config import (
    PollerConfig,
    RedlineConfig,
    find_addresses,
    first_address,
    is_documentation_domain,
    require_edgar_contact,
)

_OWNER_UA = "Redline (ianmenachery@gmail.com)"
_REPO = Path(__file__).resolve().parents[1]

_MINIMAL = """
[llm.openai]
cheap_model = "cheap"
quality_model = "quality"

[llm.anthropic]
cheap_model = "cheap"
quality_model = "quality"

[diff]

[correlator]

[poller]
edgar_user_agent = "Redline (ianmenachery@gmail.com)"

[storage]
db_path = "redline.db"
"""


def _write(tmp_path, body: str):
    path = tmp_path / "settings.toml"
    path.write_text(body, encoding="utf-8")
    return path


@pytest.fixture(autouse=True)
def _clear_env(monkeypatch):
    monkeypatch.delenv("REDLINE_EDGAR_UA", raising=False)
    monkeypatch.delenv("REDLINE_DB_PATH", raising=False)


def test_settings_value_used_when_env_unset(tmp_path):
    config = RedlineConfig.from_toml(_write(tmp_path, _MINIMAL))
    assert config.poller.edgar_user_agent == _OWNER_UA


def test_env_var_overrides_settings_value(tmp_path, monkeypatch):
    monkeypatch.setenv("REDLINE_EDGAR_UA", "Override (ianmenachery@gmail.com)")
    config = RedlineConfig.from_toml(_write(tmp_path, _MINIMAL))
    assert config.poller.edgar_user_agent == "Override (ianmenachery@gmail.com)"


@pytest.mark.parametrize("bad", ["", "Redline", "Redline (no-at-sign)"])
def test_contact_without_at_sign_is_refused(bad):
    with pytest.raises(RuntimeError, match="REDLINE_EDGAR_UA"):
        require_edgar_contact(bad)


def test_missing_contact_key_is_refused_by_the_model(tmp_path):
    # No default on PollerConfig.edgar_user_agent, so Pydantic owns this one --
    # a required field, not a policy judgment.
    body = _MINIMAL.replace(f'edgar_user_agent = "{_OWNER_UA}"', "")
    with pytest.raises(ValidationError):
        RedlineConfig.from_toml(_write(tmp_path, body))


def test_placeholder_cannot_bypass_the_guard():
    # A placeholder is the same fair-access violation as sending no contact.
    with pytest.raises(RuntimeError, match="AppName"):
        require_edgar_contact("Redline (set REDLINE_EDGAR_UA)")


def test_a_directly_constructed_config_is_still_guarded():
    # The hole the loader-side guard had: nothing built via from_toml skipped it,
    # and every test fixture, replay path and script builds PollerConfig directly.
    poller = PollerConfig(edgar_user_agent="redline")
    with pytest.raises(RuntimeError, match="REDLINE_EDGAR_UA"):
        require_edgar_contact(poller.edgar_user_agent)


@pytest.mark.parametrize("bad", [
    "Redline (you@example.com)",      # the address the README used to suggest
    "Redline (dev@example.org)",
    "Redline (ops@sub.example.net)",  # a subdomain of a reserved domain
    "Redline (qa@redline.invalid)",   # RFC 6761 reserved TLD
])
def test_documentation_domain_is_refused(bad):
    # An address on a reserved domain is well-formed and undeliverable, which is
    # the same fair-access violation as sending none -- the SEC cannot reach it.
    with pytest.raises(RuntimeError, match="RFC 2606"):
        require_edgar_contact(bad)


def test_loading_a_placeholder_does_not_raise(tmp_path, monkeypatch):
    """Loading config is not making a request.

    The read-only dashboards call ``from_toml`` inside a cached resource and
    never touch EDGAR. A bad ``REDLINE_EDGAR_UA`` secret must not be able to
    take a hosted page down over a policy that page does not exercise -- the
    refusal belongs at the point the contact is actually sent.
    """
    monkeypatch.setenv("REDLINE_EDGAR_UA", "Redline (you@example.com)")
    config = RedlineConfig.from_toml(_write(tmp_path, _MINIMAL))
    assert config.poller.edgar_user_agent == "Redline (you@example.com)"
    with pytest.raises(RuntimeError, match="RFC 2606"):
        require_edgar_contact(config.poller.edgar_user_agent)


def test_good_contact_passes_through_unchanged():
    assert require_edgar_contact(_OWNER_UA) == _OWNER_UA


# ---- address extraction ---------------------------------------------------


def test_first_address_is_the_one_definition():
    """ui_check imports this rather than carrying its own regex.

    Two extraction patterns is how the repo-wide contact scan stops covering
    the guard it exists to back up: one finds a candidate, the other parses it
    differently, and a tightening on either side desyncs them silently.
    """
    assert first_address("Redline (ian@notexample.com)") == "ian@notexample.com"  # ui-check: allow-address
    assert first_address("no contact here") is None


def test_find_addresses_returns_every_address_on_a_line():
    """The repo scan needs all of them, not just the leading one.

    A line carrying the owner's address followed by a third party's would
    otherwise pass the contact scan on the strength of the first match — the
    hole that made the scan weaker than the guard it backs up.
    """
    line = "contact ianmenachery@gmail.com or leak@notexample.com"  # ui-check: allow-address
    assert find_addresses(line) == [
        "ianmenachery@gmail.com", "leak@notexample.com",  # ui-check: allow-address
    ]
    assert find_addresses("no contact here") == []


# These two are the whole point of matching on the domain rather than the raw
# string, so they have to be spelled out; scripts/ui_check.py's contact scan is
# told to skip these specific lines rather than the whole file.
@pytest.mark.parametrize("ok", [
    "Redline (ian@notexample.com)",  # ui-check: allow-address
    "Redline (ian@myexample.org)",   # ui-check: allow-address
])
def test_lookalike_domains_are_not_refused(ok):
    # The guard matches the domain, not the raw string: a domain that merely ends
    # with a reserved one is deliverable, and rejecting it is the mirror-image
    # bug — an allowlist that refuses real contacts.
    assert require_edgar_contact(ok) == ok


def test_shipped_settings_carry_a_reachable_contact():
    # Regression: the committed config must never ship a contact-less or
    # undeliverable UA -- the README claims EDGAR fair-access compliance on it.
    config = RedlineConfig.from_toml(_REPO / "config" / "settings.toml")
    assert "@" in config.poller.edgar_user_agent
    assert not is_documentation_domain(config.poller.edgar_user_agent)

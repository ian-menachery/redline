"""Tests for the settings loader (``redline.config``).

Focus is the EDGAR contact guard: SEC fair access requires a genuine contact, so
the loader resolves ``REDLINE_EDGAR_UA`` over the settings value and refuses a
missing or malformed one at load time rather than letting it surface as a 403
partway through a run.
"""
from __future__ import annotations

import pytest

from redline.config import RedlineConfig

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
edgar_user_agent = "Redline (settings@example.com)"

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
    assert config.poller.edgar_user_agent == "Redline (settings@example.com)"


def test_env_var_overrides_settings_value(tmp_path, monkeypatch):
    monkeypatch.setenv("REDLINE_EDGAR_UA", "Redline (env@example.com)")
    config = RedlineConfig.from_toml(_write(tmp_path, _MINIMAL))
    assert config.poller.edgar_user_agent == "Redline (env@example.com)"


@pytest.mark.parametrize("bad", ["", "Redline", "Redline (no-at-sign)"])
def test_contact_without_at_sign_is_refused(tmp_path, bad):
    body = _MINIMAL.replace('"Redline (settings@example.com)"', f'"{bad}"')
    with pytest.raises(RuntimeError, match="REDLINE_EDGAR_UA"):
        RedlineConfig.from_toml(_write(tmp_path, body))


def test_missing_contact_key_is_refused(tmp_path):
    body = _MINIMAL.replace('edgar_user_agent = "Redline (settings@example.com)"', "")
    with pytest.raises(RuntimeError, match="REDLINE_EDGAR_UA"):
        RedlineConfig.from_toml(_write(tmp_path, body))


def test_placeholder_env_var_cannot_bypass_the_guard(tmp_path, monkeypatch):
    # A placeholder is the same fair-access violation as sending no contact.
    monkeypatch.setenv("REDLINE_EDGAR_UA", "Redline (set REDLINE_EDGAR_UA)")
    with pytest.raises(RuntimeError, match="AppName"):
        RedlineConfig.from_toml(_write(tmp_path, _MINIMAL))


def test_shipped_settings_carry_a_valid_contact():
    # Regression: the committed config must never ship a contact-less UA.
    config = RedlineConfig.from_toml("config/settings.toml")
    assert "@" in config.poller.edgar_user_agent

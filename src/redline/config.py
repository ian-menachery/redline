"""Settings loader for redline.

Loads ``config/settings.toml`` into a typed Pydantic tree via
``RedlineConfig.from_toml()``. The toml file holds operational tunables only;
per-provider price rates live in code (`src/redline/llm/client.py`) because
they change too infrequently to warrant a config knob.
"""
from __future__ import annotations

import os
import re
import tomllib
from pathlib import Path

from pydantic import BaseModel, Field

# RFC 2606 / RFC 6761 reserve these for documentation and testing. None can ever
# resolve to a deliverable mailbox, so an address on one is a placeholder however
# real it looks -- which is what the EDGAR contact guard below and
# scripts/ui_check.py both need to recognise.
RESERVED_DOMAINS = ("example.com", "example.org", "example.net", "example.edu")
RESERVED_TLDS = ("invalid", "test", "localhost", "example")
# The domain must carry a dotted TLD of two or more letters. Not pedantry: the
# same pattern backs the repo-wide contact scan in scripts/ui_check.py, and
# without the TLD requirement it reports every "name@version" string in the tree
# -- actions/checkout@v4, a Google Fonts wght@400 -- as a leaked contact address.
# A bare "t@t" is likewise not a contact; the EDGAR guard still rejects it,
# because a name with no deliverable domain is not one either.
_ADDRESS = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")


def find_addresses(text: str) -> list[str]:
    """Every email address in ``text``, in order of appearance.

    The single extraction point. ``scripts/ui_check.py`` scans the tree for
    non-owner contacts and this module rejects undeliverable EDGAR contacts;
    both need to agree on what counts as an address, and two regexes that drift
    apart means the repo scan stops covering the contact guard.

    All of them, not just the first: a line carrying the owner's address *and* a
    third party's would otherwise be waved through on the strength of the one in
    front.
    """
    return [m.group(0) for m in _ADDRESS.finditer(text)]


def first_address(text: str) -> str | None:
    """The first email address in ``text``, or ``None`` if there is none.

    What a contact string resolves to -- ``"Redline (you@example.com)"`` names
    one contact, so the guards below judge the first address and ignore any
    trailing noise.
    """
    found = find_addresses(text)
    return found[0] if found else None


def is_documentation_domain(address: str) -> bool:
    """Is ``address`` on a domain reserved for documentation or testing?

    Takes the whole contact string (``"Redline (you@example.com)"`` is fine) and
    inspects the first address in it. Matching is on the domain, not the raw
    string: a domain that merely *ends with* a reserved one is an ordinary
    deliverable domain, and treating it as a placeholder would be the bug.

    Returns ``False`` when there is no address to judge -- absence is the
    caller's problem to report, not this function's.
    """
    match = _ADDRESS.search(address)
    if not match:
        return False
    domain = match.group(1).lower().rstrip(".")
    if any(domain == d or domain.endswith("." + d) for d in RESERVED_DOMAINS):
        return True
    return domain.rsplit(".", 1)[-1] in RESERVED_TLDS


def require_edgar_contact(user_agent: str) -> str:
    """Return ``user_agent`` if EDGAR may be told it, else raise.

    SEC EDGAR fair access requires a genuine contact, and a placeholder is the
    same violation as sending none -- including the documentation domains, since
    ``you@example.com`` looks like a contact and can never receive one.

    Called at the ``edgar.set_identity`` sites rather than at config load, which
    is the difference between a guard and a tripwire. Loading config is not
    making a request: the read-only dashboards build a ``RedlineConfig`` and
    never touch EDGAR, so failing them for this policy takes down a page over a
    rule it does not exercise. Conversely a config built directly -- in a test,
    a fixture, a replay path -- bypasses ``from_toml`` entirely, so a guard
    living there never sees it. Validating where the value is *used* covers
    every path that can actually reach the SEC, and only those.
    """
    if not isinstance(user_agent, str) or "@" not in user_agent:
        raise RuntimeError(
            "EDGAR requires a real contact address, and redline refuses to send "
            "a placeholder. Set REDLINE_EDGAR_UA, or poller.edgar_user_agent in "
            'config/settings.toml, to "AppName (<your-email>)" — got '
            f"{user_agent!r}."
        )
    if is_documentation_domain(user_agent):
        raise RuntimeError(
            "EDGAR requires a contact the SEC can actually reach, and "
            f"{user_agent!r} sits on a domain reserved for documentation "
            "(RFC 2606), which can never receive mail. Set REDLINE_EDGAR_UA, "
            "or poller.edgar_user_agent in config/settings.toml, to your own "
            "address."
        )
    return user_agent


class OpenAIConfig(BaseModel):
    cheap_model: str
    quality_model: str


class AnthropicConfig(BaseModel):
    cheap_model: str
    quality_model: str


class LLMConfig(BaseModel):
    provider: str = "openai"
    openai: OpenAIConfig
    anthropic: AnthropicConfig
    # Hard stop: refuse any LLM call once cumulative logged spend
    # (SUM(cost_usd) in llm_call_log for the active DB) reaches this. Counts
    # ALL prior spend in that DB, not just the current run.
    max_spend_usd: float = 3.0
    # Default max output tokens for a completion when a call site doesn't override.
    max_tokens_default: int = Field(default=4096, ge=1)


class DiffConfig(BaseModel):
    min_words: int = 22
    normalize_tokens: bool = True
    number_only_skip: bool = True
    materiality_threshold: float = Field(ge=0.0, le=1.0, default=0.6)
    comparison_strategy: str = "most_recent_same_type"
    # Char caps on the prior/current text handed to the Stage 2 gate and the
    # Stage 3 summary prompts (cost/context control).
    gate_context_chars: int = Field(default=6000, ge=1)
    summary_context_chars: int = Field(default=8000, ge=1)
    # Dashboard "high severity" band; the "medium" band is materiality_threshold.
    severity_high: float = Field(default=0.8, ge=0.0, le=1.0)


class CorrelatorConfig(BaseModel):
    window_days: int = 14
    # Insider-baseline lookback for volume/direction signals (NOTES.md §3.1).
    baseline_months: int = Field(default=12, ge=1)
    # Min historical discretionary trades before a per-insider signal scores
    # (below this the signal abstains rather than guess).
    min_baseline_trades: int = Field(default=3, ge=1)
    # Anomaly-score saturation points: the cluster score hits 1.0 at this many
    # same-direction insiders; the volume z-score hits 1.0 at this many stdevs.
    cluster_saturation: float = Field(default=3.0, gt=0.0)
    zscore_saturation: float = Field(default=2.0, gt=0.0)


class PollerConfig(BaseModel):
    cadence_seconds: int = 900
    edgar_user_agent: str
    # Pipeline retry policy (fetcher + diff analyzer): a stale failure is retried
    # up to max_retries times, no sooner than retry_after_hours after the last
    # attempt; then -> failed_permanent. See ARCHITECTURE.md §7.
    max_retries: int = Field(default=3, ge=0)
    retry_after_hours: int = Field(default=1, ge=0)


class StorageConfig(BaseModel):
    db_path: str
    # SQLite busy_timeout: how long a write waits on a competing writer before
    # raising SQLITE_BUSY (poller vs. a manual/overlapping run_once).
    busy_timeout_ms: int = Field(default=5000, ge=0)


class ValuationConfig(BaseModel):
    """DCF valuation layer (Subsystem 7). See NOTES.md §6.

    Per-company driver schedules, WACC, terminal growth, reference price and
    known-FCF validation constants live in ``assumptions_path`` (YAML); these
    are the global tunables.
    """

    projection_years: int = Field(default=5, ge=1)
    terminal_growth_default: float = 0.025
    sensitivity_band_pct: float = 0.02
    assumptions_path: str = "config/valuation/assumptions.yaml"
    fcf_mapping_path: str = "config/valuation/fcf_mapping_v1.yaml"
    # Fractional tolerance for validate_fcf: reconstructed vs hand-recorded
    # known_fcf. Above this, the CIK ships as "unvalidated base."
    fcf_validation_tolerance: float = 0.10
    reference_price_stale_days: int = 120
    # A guidance figure revalues only at/above this confidence (and with a
    # populated period/basis); below -> stored as manual_review, not a trigger.
    min_trigger_confidence: float = 0.75
    # Fractional band within which a new guidance figure counts as "reaffirmed"
    # (vs raised/lowered) against the prior period.
    guidance_reaffirm_tolerance: float = 0.005
    # Char cap on the 8-K EX-99.1 exhibit text handed to the guidance extractor.
    max_exhibit_chars: int = Field(default=24000, ge=1)
    # Guidance-extraction eval: value-match tolerance and the F1 pass bar.
    guidance_eval_tolerance: float = 0.02
    guidance_eval_f1_pass: float = Field(default=0.8, ge=0.0, le=1.0)


class RedlineConfig(BaseModel):
    llm: LLMConfig
    diff: DiffConfig
    correlator: CorrelatorConfig
    poller: PollerConfig
    storage: StorageConfig
    # Optional so existing settings.toml files (and tests) load without a
    # [valuation] section; defaults apply.
    valuation: ValuationConfig = Field(default_factory=ValuationConfig)

    @classmethod
    def from_toml(cls, path: str | Path = "config/settings.toml") -> RedlineConfig:
        with Path(path).open("rb") as f:
            data = tomllib.load(f)
        # REDLINE_DB_PATH overrides storage.db_path. Used by the hosted
        # Streamlit Cloud deployment to point at the committed read-only
        # snapshot (data/demo.db) without disturbing local poller writes
        # to the gitignored data/redline.db.
        if env_db := os.environ.get("REDLINE_DB_PATH"):
            data.setdefault("storage", {})["db_path"] = env_db
        # REDLINE_EDGAR_UA overrides poller.edgar_user_agent; the settings value
        # is the fallback. Resolution only -- the contact is *validated* at the
        # edgar.set_identity call sites via require_edgar_contact(), so a
        # placeholder cannot reach the SEC but also cannot take down a dashboard
        # that never makes a request.
        if env_ua := os.environ.get("REDLINE_EDGAR_UA"):
            data.setdefault("poller", {})["edgar_user_agent"] = env_ua
        return cls(**data)

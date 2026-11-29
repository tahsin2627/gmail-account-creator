"""Environment loading and validation. Fails loud and early."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent


class ConfigError(RuntimeError):
    pass


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int, lo: int, hi: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    try:
        val = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer, got {raw!r}") from exc
    if not lo <= val <= hi:
        raise ConfigError(f"{name} must be between {lo} and {hi}, got {val}")
    return val


def _csv(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name)
    if not raw:
        return default
    return [part.strip() for part in raw.split(",") if part.strip()]


@dataclass(frozen=True)
class Config:
    engine: str
    headless: bool

    skip_mode: str
    skip_wait_ms: int
    skip_strategies: list[str]
    skip_confirm_modal: bool
    abort_on_locked: bool

    recovery_enabled: bool
    recovery_provider: str

    captcha_chain: list[str]
    nopecha_key: str | None
    omo_key: str | None

    sms_provider: str
    sms_verify_api_key: str | None
    sms_country: int
    sms_service: str
    sms_code_timeout_ms: int

    pool_low: int
    pool_high: int
    harvest_low: int
    harvest_high: int
    max_concurrency: int
    max_attempts: int
    ip_trust_preflight: bool

    harvest_interval_s: int
    probe_concurrency: int
    probe_timeout_s: int
    country_filter: list[str] = field(default_factory=list)

    db_path: Path = ROOT / "data" / "factory.db"
    log_level: str = "info"
    log_file: Path = ROOT / "logs" / "factory.log"

    @property
    def root(self) -> Path:
        return ROOT


def load_config(env_file: Path | None = None) -> Config:
    load_dotenv(env_file or ROOT / ".env", override=False)

    engine = (os.getenv("ENGINE") or "camoufox").strip().lower()
    if engine not in {"camoufox", "chromium"}:
        raise ConfigError("ENGINE must be 'camoufox' or 'chromium'")

    skip_mode = (os.getenv("SKIP_MODE") or "always").strip().lower()
    if skip_mode not in {"always", "prefer", "never"}:
        raise ConfigError("SKIP_MODE must be always|prefer|never")

    strategies = _csv("SKIP_STRATEGIES", ["recovery_email", "link", "empty_next", "reload"])
    known = {"recovery_email", "link", "empty_next", "reload"}
    unknown = set(strategies) - known
    if unknown:
        raise ConfigError(f"unknown SKIP_STRATEGIES: {sorted(unknown)}")

    chain = _csv("CAPTCHA_CHAIN", ["nopecha", "omo"])
    bad_chain = set(chain) - {"nopecha", "omo"}
    if bad_chain:
        raise ConfigError(f"unknown CAPTCHA_CHAIN entries: {sorted(bad_chain)}")

    cfg = Config(
        engine=engine,
        headless=_bool("HEADLESS", False),
        skip_mode=skip_mode,
        skip_wait_ms=_int("SKIP_WAIT_MS", 12000, 1000, 60000),
        skip_strategies=strategies,
        skip_confirm_modal=_bool("SKIP_CONFIRM_MODAL", True),
        abort_on_locked=_bool("ABORT_ON_LOCKED", True),
        recovery_enabled=_bool("RECOVERY_ENABLED", True),
        recovery_provider=(os.getenv("RECOVERY_PROVIDER") or "mailtm").strip().lower(),
        captcha_chain=chain,
        nopecha_key=os.getenv("NOPECHA_KEY") or None,
        omo_key=os.getenv("OMOCAPTCHA_KEY") or None,
        sms_provider=(os.getenv("SMS_PROVIDER") or "smsverification").strip().lower(),
        sms_verify_api_key=os.getenv("SMS_VERIFY_API_KEY") or None,
        sms_country=_int("SMS_COUNTRY", 0, 0, 999),
        sms_service=(os.getenv("SMS_SERVICE") or "go").strip(),
        sms_code_timeout_ms=_int("SMS_CODE_TIMEOUT_MS", 180000, 10000, 900000),
        pool_low=_int("POOL_LOW", 6, 1, 500),
        pool_high=_int("POOL_HIGH", 30, 1, 2000),
        harvest_low=_int("HARVEST_LOW", 10, 1, 500),
        harvest_high=_int("HARVEST_HIGH", 30, 1, 2000),
        max_concurrency=_int("MAX_CONCURRENCY", 4, 1, 12),
        max_attempts=_int("MAX_ATTEMPTS", 3, 1, 10),
        ip_trust_preflight=_bool("IP_TRUST_PREFLIGHT", True),
        harvest_interval_s=_int("HARVEST_INTERVAL_S", 600, 30, 86400),
        probe_concurrency=_int("PROBE_CONCURRENCY", 40, 1, 200),
        probe_timeout_s=_int("PROBE_TIMEOUT_S", 8, 2, 60),
        country_filter=[c.upper() for c in _csv("COUNTRY_FILTER", [])],
        db_path=Path(os.getenv("DB_PATH") or ROOT / "data" / "factory.db"),
        log_level=(os.getenv("LOG_LEVEL") or "info").strip().lower(),
        log_file=Path(os.getenv("LOG_FILE") or ROOT / "logs" / "factory.log"),
    )

    if cfg.pool_low >= cfg.pool_high:
        raise ConfigError("POOL_LOW must be less than POOL_HIGH")
    if cfg.harvest_low >= cfg.harvest_high:
        raise ConfigError("HARVEST_LOW must be less than HARVEST_HIGH")
    if cfg.skip_mode == "prefer" and not cfg.sms_verify_api_key:
        raise ConfigError("SKIP_MODE=prefer needs SMS_VERIFY_API_KEY")
    if cfg.log_level not in {"trace", "debug", "info", "warn", "error"}:
        raise ConfigError("LOG_LEVEL must be trace|debug|info|warn|error")

    return cfg

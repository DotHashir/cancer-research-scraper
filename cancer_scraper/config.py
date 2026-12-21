"""Central configuration. Values can be overridden with environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path | None = None) -> None:
    """Load key=value pairs from a .env file into os.environ without overriding existing vars."""
    env_path = path if path is not None else PROJECT_ROOT / ".env"
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        os.environ.setdefault(key, value)


load_dotenv()


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass
class Settings:
    # An honest, identifiable User-Agent. We do NOT impersonate browsers in plain HTTP mode.
    user_agent: str = field(
        default_factory=lambda: os.environ.get(
            "CRS_USER_AGENT",
            "CancerResearchCollector/1.0 (academic project; contact: info@victreat.com)",
        )
    )
    request_timeout: float = field(default_factory=lambda: _env_float("CRS_TIMEOUT", 20.0))
    browser_timeout_ms: int = field(default_factory=lambda: _env_int("CRS_BROWSER_TIMEOUT_MS", 30000))

    # Politeness: minimum seconds between two requests to the same domain.
    min_domain_interval: float = field(default_factory=lambda: _env_float("CRS_MIN_INTERVAL", 2.0))

    # Failure handling: a domain is "opened" (skipped) after this many consecutive failures...
    failure_threshold: int = field(default_factory=lambda: _env_int("CRS_FAILURE_THRESHOLD", 2))
    # ...for this many seconds.
    failure_cooldown: float = field(default_factory=lambda: _env_float("CRS_FAILURE_COOLDOWN", 900.0))
    # Retries are only performed for transient errors (timeouts / connection errors).
    max_retries: int = field(default_factory=lambda: _env_int("CRS_MAX_RETRIES", 1))

    respect_robots_txt: bool = field(default_factory=lambda: os.environ.get("CRS_RESPECT_ROBOTS", "1") != "0")
    enable_browser: bool = field(default_factory=lambda: os.environ.get("CRS_ENABLE_BROWSER", "1") != "0")

    # Pages whose visible text is shorter than this are considered "needs JavaScript".
    min_content_chars: int = field(default_factory=lambda: _env_int("CRS_MIN_CONTENT_CHARS", 400))

    db_path: Path = field(
        default_factory=lambda: Path(os.environ.get("CRS_DB_PATH", PROJECT_ROOT / "data" / "research.db"))
    )
    export_dir: Path = field(
        default_factory=lambda: Path(os.environ.get("CRS_EXPORT_DIR", PROJECT_ROOT / "exports"))
    )


settings = Settings()

"""Local config: API credentials and data directory."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values


def default_home() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return base / "Creator"
    mac = Path.home() / "Library" / "Application Support" / "Creator"
    if (Path.home() / "Library" / "Application Support").is_dir():
        return mac
    return Path.home() / ".creator"


@dataclass(frozen=True)
class Settings:
    home: Path
    api_base_url: str = "https://api.openai.com/v1"
    api_key: str = field(default="", repr=False)
    model: str = "gpt-4.1-mini"
    env_file: Path | None = None
    job_minutes: float = 40.0


def load_settings(env_file: Path | None = None) -> Settings:
    if env_file is None:
        local = Path.cwd() / ".env"
        global_file = default_home() / ".env"
        env_file = local if local.is_file() else global_file if global_file.is_file() else None
    values: dict[str, str | None] = {}
    if env_file is not None:
        env_file = env_file.expanduser().resolve()
        if not env_file.is_file():
            raise ValueError("Configuration file does not exist.")
        values = dict(dotenv_values(env_file, encoding="utf-8-sig", interpolate=False))

    def value(name: str, default: str = "") -> str:
        return (values.get(name) or default).strip()

    home = Path(value("CREATOR_HOME", str(default_home()))).expanduser()
    if not home.is_absolute():
        home = (env_file.parent if env_file else Path.cwd()) / home
    base = value("CREATOR_API_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    return Settings(
        home=home.resolve(),
        api_base_url=base,
        api_key=value("CREATOR_API_KEY", ""),
        model=value("CREATOR_MODEL", "gpt-4.1-mini") or "gpt-4.1-mini",
        env_file=env_file,
        job_minutes=float(value("CREATOR_JOB_MINUTES", "40") or "40"),
    )

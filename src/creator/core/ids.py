"""Small helpers shared by the pipeline."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime


def new_id() -> str:
    return secrets.token_hex(8)


def now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def job_id() -> str:
    return datetime.now(UTC).strftime("%Y%m%d-%H%M%S-") + new_id()[:4]

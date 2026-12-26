"""Utilitas waktu untuk timestamp ISO 8601 UTC."""

from __future__ import annotations

from datetime import datetime, timezone


def utc_now() -> str:
    """Mengembalikan waktu UTC saat ini, misalnya ``2026-12-24T20:30:00Z``."""

    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )

"""Layanan pengaturan aplikasi di tabel ``settings``."""

from __future__ import annotations

import sqlite3
from typing import Any

from ..core.constants import DEFAULT_SETTINGS
from ..core.modes import parse_mode
from ..core.time_utils import utc_now
from ..db import get_db


def read_settings(connection: sqlite3.Connection | None = None) -> dict[str, str]:
    """Membaca semua pengaturan yang dikenal dengan nilai bawaan sebagai fallback."""

    db = connection or get_db()
    values = dict(DEFAULT_SETTINGS)
    rows = db.execute("SELECT key, value FROM settings").fetchall()
    for row in rows:
        key = row["key"]
        if key in values:
            values[key] = row["value"]
    return values


def write_setting(
    connection: sqlite3.Connection,
    key: str,
    value: str,
    *,
    now: str | None = None,
) -> None:
    """Menulis satu pengaturan yang dikenal menggunakan query berparameter."""

    if key not in DEFAULT_SETTINGS:
        raise KeyError(f"Pengaturan tidak dikenal: {key}")

    timestamp = now or utc_now()
    connection.execute(
        """
        INSERT INTO settings (key, value, updated_at)
        VALUES (?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET
            value = excluded.value,
            updated_at = excluded.updated_at
        """,
        (key, str(value), timestamp),
    )


def get_public_settings() -> dict[str, Any]:
    """Mengembalikan pengaturan yang aman ditampilkan melalui API."""

    values = read_settings()
    return {
        "current_mode": parse_mode(values["current_mode"]).value,
        "authorized_home_subnet": values["authorized_home_subnet"],
        "authorized_at": values["authorized_at"] or None,
        "mode_confirmed_at": values["mode_confirmed_at"] or None,
        "discovery_confirmed_at": values["discovery_confirmed_at"] or None,
        "monitoring_enabled": values["monitoring_enabled"] == "1",
    }

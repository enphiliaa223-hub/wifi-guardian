"""Layanan riwayat peristiwa keamanan lokal (tabel ``security_events``)."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from ..core.constants import EVENT_SEVERITIES, EVENT_TYPES
from ..core.errors import NotFoundError
from ..core.time_utils import utc_now
from ..db import get_db, transaction

_MAX_METADATA_BYTES = 2000


def _row_to_event(row: sqlite3.Row) -> dict[str, Any]:
    try:
        metadata = json.loads(row["metadata_json"] or "{}")
    except (TypeError, json.JSONDecodeError):
        metadata = {}
    if not isinstance(metadata, dict):
        metadata = {}

    return {
        "id": row["id"],
        "event_type": row["event_type"],
        "severity": row["severity"],
        "title": row["title"],
        "message": row["message"],
        "source": row["source"],
        "related_device_id": row["related_device_id"],
        "metadata": metadata,
        "acknowledged": row["acknowledged_at"] is not None,
        "acknowledged_at": row["acknowledged_at"],
        "created_at": row["created_at"],
    }


def insert_event(
    connection: sqlite3.Connection,
    *,
    event_type: str,
    severity: str,
    title: str,
    message: str,
    source: str = "system",
    related_device_id: int | None = None,
    metadata: dict[str, Any] | None = None,
    created_at: str | None = None,
) -> dict[str, Any]:
    """Menyisipkan peristiwa di dalam transaksi milik pemanggil.

    Fungsi ini internal; route tidak boleh memanggilnya dengan input mentah.
    Nilai tetap melewati validasi daftar putih dan query berparameter.
    """

    if event_type not in EVENT_TYPES:
        raise ValueError(f"event_type tidak dikenal: {event_type}")
    if severity not in EVENT_SEVERITIES:
        raise ValueError(f"severity tidak dikenal: {severity}")

    clean_title = str(title).strip()
    clean_message = str(message).strip()
    clean_source = str(source).strip() or "system"
    if not clean_title or len(clean_title) > 120:
        raise ValueError("Judul event harus 1–120 karakter.")
    if not clean_message or len(clean_message) > 500:
        raise ValueError("Pesan event harus 1–500 karakter.")
    if len(clean_source) > 40:
        raise ValueError("Sumber event maksimal 40 karakter.")

    metadata_dict = dict(metadata) if metadata else {}
    try:
        metadata_json = json.dumps(
            metadata_dict, ensure_ascii=False, separators=(",", ":"), sort_keys=True
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("Metadata event harus dapat diserialisasi ke JSON.") from exc
    if len(metadata_json.encode("utf-8")) > _MAX_METADATA_BYTES:
        raise ValueError("Metadata event terlalu besar.")

    timestamp = created_at or utc_now()
    cursor = connection.execute(
        """
        INSERT INTO security_events (
            event_type, severity, title, message, source,
            related_device_id, metadata_json, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            event_type,
            severity,
            clean_title,
            clean_message,
            clean_source,
            related_device_id,
            metadata_json,
            timestamp,
        ),
    )
    row = connection.execute(
        "SELECT * FROM security_events WHERE id = ?", (cursor.lastrowid,)
    ).fetchone()
    return _row_to_event(row)


def record_event(
    *,
    event_type: str,
    severity: str,
    title: str,
    message: str,
    source: str = "system",
    related_device_id: int | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Mencatat satu peristiwa dalam transaksi tersendiri."""

    with transaction() as connection:
        return insert_event(
            connection,
            event_type=event_type,
            severity=severity,
            title=title,
            message=message,
            source=source,
            related_device_id=related_device_id,
            metadata=metadata,
        )


def get_event(event_id: int) -> dict[str, Any]:
    row = get_db().execute(
        "SELECT * FROM security_events WHERE id = ?", (event_id,)
    ).fetchone()
    if row is None:
        raise NotFoundError("Peristiwa keamanan tidak ditemukan.", code="event_not_found")
    return _row_to_event(row)


def list_events(
    *,
    event_type: str | None = None,
    severity: str | None = None,
    acknowledged: bool | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """Mengembalikan daftar peristiwa terbaru beserta jumlah total terfilter."""

    if event_type is not None and event_type not in EVENT_TYPES:
        raise ValueError(f"event_type tidak dikenal: {event_type}")
    if severity is not None and severity not in EVENT_SEVERITIES:
        raise ValueError(f"severity tidak dikenal: {severity}")

    clauses: list[str] = []
    params: list[Any] = []

    if event_type is not None:
        clauses.append("event_type = ?")
        params.append(event_type)
    if severity is not None:
        clauses.append("severity = ?")
        params.append(severity)
    if acknowledged is True:
        clauses.append("acknowledged_at IS NOT NULL")
    elif acknowledged is False:
        clauses.append("acknowledged_at IS NULL")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    connection = get_db()
    total = connection.execute(
        f"SELECT COUNT(*) AS total FROM security_events {where_sql}", params
    ).fetchone()["total"]

    rows = connection.execute(
        f"""
        SELECT * FROM security_events
        {where_sql}
        ORDER BY created_at DESC, id DESC
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()

    return [_row_to_event(row) for row in rows], int(total)


def acknowledge_event(event_id: int) -> dict[str, Any]:
    """Menandai peristiwa telah diketahui; idempoten."""

    with transaction() as connection:
        row = connection.execute(
            "SELECT * FROM security_events WHERE id = ?", (event_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(
                "Peristiwa keamanan tidak ditemukan.", code="event_not_found"
            )
        if row["acknowledged_at"] is None:
            connection.execute(
                "UPDATE security_events SET acknowledged_at = ? WHERE id = ?",
                (utc_now(), event_id),
            )
            row = connection.execute(
                "SELECT * FROM security_events WHERE id = ?", (event_id,)
            ).fetchone()
        return _row_to_event(row)

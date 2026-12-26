"""Layanan metadata laporan keamanan (tabel ``reports``).

Pembuatan berkas HTML/PDF dan pengambilan snapshot jaringan diimplementasikan
pada Tahap 8. Tahap 3 menyediakan penyimpanan metadata yang aman.
"""

from __future__ import annotations

import re
from pathlib import Path
import sqlite3
from typing import Any

from ..core.constants import REPORT_FORMATS, REPORT_TYPES
from ..core.errors import NotFoundError, ValidationError
from ..core.time_utils import utc_now
from ..db import get_db, transaction
from .event_service import insert_event

_SAFE_FILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")


def _row_to_report(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "report_type": row["report_type"],
        "title": row["title"],
        "report_format": row["report_format"],
        "status": row["status"],
        "summary": row["summary"],
        "overall_score": row["overall_score"],
        "file_name": row["file_name"],
        "generated_at": row["generated_at"],
    }


def get_report(report_id: int) -> dict[str, Any]:
    row = get_db().execute(
        "SELECT * FROM reports WHERE id = ?", (report_id,)
    ).fetchone()
    if row is None:
        raise NotFoundError("Laporan tidak ditemukan.", code="report_not_found")
    return _row_to_report(row)


def list_reports(
    *, limit: int = 50, offset: int = 0
) -> tuple[list[dict[str, Any]], int]:
    connection = get_db()
    total = connection.execute("SELECT COUNT(*) AS total FROM reports").fetchone()[
        "total"
    ]
    rows = connection.execute(
        """
        SELECT * FROM reports
        ORDER BY generated_at DESC, id DESC
        LIMIT ? OFFSET ?
        """,
        (limit, offset),
    ).fetchall()
    return [_row_to_report(row) for row in rows], int(total)


def create_report(
    *,
    title: str,
    report_format: str,
    summary: str | None = None,
    overall_score: int | None = None,
    file_name: str | None = None,
    report_type: str = "security_assessment",
) -> dict[str, Any]:
    """Menyimpan metadata laporan yang dihasilkan layanan tepercaya."""

    if not isinstance(title, str) or not title.strip():
        raise ValidationError("Judul laporan wajib diisi.", field="title")
    clean_title = title.strip()
    if len(clean_title) > 160:
        raise ValidationError("Judul laporan maksimal 160 karakter.", field="title")

    if report_type not in REPORT_TYPES:
        raise ValidationError("Jenis laporan tidak dikenal.", field="report_type")
    if report_format not in REPORT_FORMATS:
        raise ValidationError(
            "Format laporan harus 'html' atau 'pdf'.", field="report_format"
        )

    clean_summary: str | None = None
    if summary is not None:
        if not isinstance(summary, str):
            raise ValidationError("Ringkasan harus berupa teks.", field="summary")
        clean_summary = summary.strip() or None
        if clean_summary is not None and len(clean_summary) > 1000:
            raise ValidationError("Ringkasan maksimal 1000 karakter.", field="summary")

    if overall_score is not None:
        if (
            isinstance(overall_score, bool)
            or not isinstance(overall_score, int)
            or not 0 <= overall_score <= 100
        ):
            raise ValidationError(
                "Skor keseluruhan harus bilangan bulat 0–100.",
                field="overall_score",
            )

    clean_file_name: str | None = None
    if file_name is not None:
        if not isinstance(file_name, str) or _SAFE_FILE_NAME.fullmatch(
            file_name.strip()
        ) is None or ".." in file_name:
            raise ValidationError(
                "Nama berkas laporan tidak aman atau formatnya tidak valid.",
                field="file_name",
            )
        clean_file_name = file_name.strip()

    now = utc_now()
    with transaction() as connection:
        cursor = connection.execute(
            """
            INSERT INTO reports (
                report_type, title, report_format, status, summary,
                overall_score, file_name, generated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                report_type,
                clean_title,
                report_format,
                "generated",
                clean_summary,
                overall_score,
                clean_file_name,
                now,
            ),
        )
        report_id = int(cursor.lastrowid)
        insert_event(
            connection,
            event_type="report_generated",
            severity="info",
            title="Laporan keamanan dibuat",
            message=f"Laporan '{clean_title}' ({report_format.upper()}) berhasil dicatat.",
            source="reports",
            metadata={
                "report_id": report_id,
                "report_format": report_format,
                "report_type": report_type,
            },
            created_at=now,
        )

    return get_report(report_id)


def delete_report(report_id: int) -> dict[str, Any]:
    with transaction() as connection:
        row = connection.execute(
            "SELECT * FROM reports WHERE id = ?", (report_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError("Laporan tidak ditemukan.", code="report_not_found")
        connection.execute("DELETE FROM reports WHERE id = ?", (report_id,))
        report = _row_to_report(row)

    # hapus file di direktori reports (best effort, aman)
    file_name = report.get("file_name")
    if file_name:
        try:
            from flask import current_app
            cfg = current_app.config.get("APP_CONFIG")
            base = cfg.reports_dir if cfg is not None else None
            if base is not None:
                path = (Path(base) / file_name).resolve()
                if Path(base).resolve() in path.parents and path.exists() and path.is_file():
                    path.unlink()
                sidecar = path.with_name(path.name + ".json")
                if Path(base).resolve() in sidecar.parents and sidecar.exists() and sidecar.is_file():
                    sidecar.unlink()
        except Exception:
            pass
    return report

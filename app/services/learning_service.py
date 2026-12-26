"""Layanan progres belajar dan hasil kuis (tanpa data pribadi)."""

from __future__ import annotations

import sqlite3
from typing import Any

from ..core.constants import (
    LEARNING_LEVELS,
    LEARNING_STATUSES,
    MAX_QUIZ_TOTAL,
    QUIZ_PASS_SCORE,
)
from ..core.errors import NotFoundError, ValidationError
from ..core.time_utils import utc_now
from ..db import get_db, transaction


def _row_to_progress(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "lesson_key": row["lesson_key"],
        "level": row["level"],
        "status": row["status"],
        "completed": row["status"] == "completed",
        "completed_at": row["completed_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _row_to_quiz_result(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "quiz_key": row["quiz_key"],
        "lesson_key": row["lesson_key"],
        "level": row["level"],
        "correct_count": row["correct_count"],
        "total_count": row["total_count"],
        "score": row["score"],
        "passed": bool(row["passed"]),
        "pass_score": QUIZ_PASS_SCORE,
        "created_at": row["created_at"],
    }


def get_progress(lesson_key: str) -> dict[str, Any]:
    row = get_db().execute(
        "SELECT * FROM learning_progress WHERE lesson_key = ?", (lesson_key,)
    ).fetchone()
    if row is None:
        raise NotFoundError(
            "Progres materi tidak ditemukan.", code="progress_not_found"
        )
    return _row_to_progress(row)


def list_progress(
    *,
    level: int | None = None,
    status: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    if level is not None and level not in LEARNING_LEVELS:
        raise ValueError(f"Level tidak dikenal: {level}")
    if status is not None and status not in LEARNING_STATUSES:
        raise ValueError(f"Status tidak dikenal: {status}")

    clauses: list[str] = []
    params: list[Any] = []
    if level is not None:
        clauses.append("level = ?")
        params.append(level)
    if status is not None:
        clauses.append("status = ?")
        params.append(status)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    connection = get_db()
    total = connection.execute(
        f"SELECT COUNT(*) AS total FROM learning_progress {where_sql}", params
    ).fetchone()["total"]
    rows = connection.execute(
        f"""
        SELECT * FROM learning_progress
        {where_sql}
        ORDER BY level ASC, lesson_key ASC
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [_row_to_progress(row) for row in rows], int(total)


def upsert_progress(lesson_key: str, *, level: int, status: str) -> dict[str, Any]:
    if level not in LEARNING_LEVELS:
        raise ValidationError("Level harus antara 1 dan 5.", field="level")
    if status not in LEARNING_STATUSES:
        raise ValidationError(
            "Status harus 'in_progress' atau 'completed'.", field="status"
        )

    now = utc_now()
    with transaction() as connection:
        existing = connection.execute(
            "SELECT * FROM learning_progress WHERE lesson_key = ?", (lesson_key,)
        ).fetchone()
        if existing is None:
            completed_at = now if status == "completed" else None
            connection.execute(
                """
                INSERT INTO learning_progress (
                    lesson_key, level, status, completed_at, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (lesson_key, level, status, completed_at, now, now),
            )
        else:
            completed_at = None
            if status == "completed":
                completed_at = existing["completed_at"] or now
            connection.execute(
                """
                UPDATE learning_progress
                SET level = ?, status = ?, completed_at = ?, updated_at = ?
                WHERE lesson_key = ?
                """,
                (level, status, completed_at, now, lesson_key),
            )

    return get_progress(lesson_key)


def delete_progress(lesson_key: str) -> None:
    with transaction() as connection:
        existing = connection.execute(
            "SELECT id FROM learning_progress WHERE lesson_key = ?", (lesson_key,)
        ).fetchone()
        if existing is None:
            raise NotFoundError(
                "Progres materi tidak ditemukan.", code="progress_not_found"
            )
        connection.execute(
            "DELETE FROM learning_progress WHERE lesson_key = ?", (lesson_key,)
        )


def get_quiz_result(result_id: int) -> dict[str, Any]:
    row = get_db().execute(
        "SELECT * FROM quiz_results WHERE id = ?", (result_id,)
    ).fetchone()
    if row is None:
        raise NotFoundError("Hasil kuis tidak ditemukan.", code="quiz_result_not_found")
    return _row_to_quiz_result(row)


def list_quiz_results(
    *,
    quiz_key: str | None = None,
    level: int | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    if level is not None and level not in LEARNING_LEVELS:
        raise ValueError(f"Level tidak dikenal: {level}")

    clauses: list[str] = []
    params: list[Any] = []
    if quiz_key is not None:
        clauses.append("quiz_key = ?")
        params.append(quiz_key)
    if level is not None:
        clauses.append("level = ?")
        params.append(level)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    connection = get_db()
    total = connection.execute(
        f"SELECT COUNT(*) AS total FROM quiz_results {where_sql}", params
    ).fetchone()["total"]
    rows = connection.execute(
        f"""
        SELECT * FROM quiz_results
        {where_sql}
        ORDER BY created_at DESC, id DESC
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [_row_to_quiz_result(row) for row in rows], int(total)


def record_quiz_result(
    *,
    quiz_key: str,
    lesson_key: str | None,
    level: int,
    correct_count: int,
    total_count: int,
) -> dict[str, Any]:
    if level not in LEARNING_LEVELS:
        raise ValidationError("Level harus antara 1 dan 5.", field="level")
    if (
        isinstance(total_count, bool)
        or not isinstance(total_count, int)
        or not 1 <= total_count <= MAX_QUIZ_TOTAL
    ):
        raise ValidationError(
            f"Total soal harus antara 1 dan {MAX_QUIZ_TOTAL}.", field="total_count"
        )
    if (
        isinstance(correct_count, bool)
        or not isinstance(correct_count, int)
        or not 0 <= correct_count <= total_count
    ):
        raise ValidationError(
            "Jumlah jawaban benar harus antara 0 dan total soal.",
            field="correct_count",
        )

    # Pembulatan setengah ke atas dengan aritmetika bilangan bulat.
    score = (correct_count * 100 + total_count // 2) // total_count
    passed = int(score >= QUIZ_PASS_SCORE)
    now = utc_now()

    with transaction() as connection:
        cursor = connection.execute(
            """
            INSERT INTO quiz_results (
                quiz_key, lesson_key, level, correct_count, total_count,
                score, passed, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                quiz_key,
                lesson_key,
                level,
                correct_count,
                total_count,
                score,
                passed,
                now,
            ),
        )
        result_id = int(cursor.lastrowid)

    return get_quiz_result(result_id)


def get_learning_path() -> dict[str, Any]:
    """Buat jalur belajar berdasarkan progres, kuis, dan audit terbaru."""
    from . import report_generator

    progress_items, _ = list_progress(limit=500, offset=0)
    progress_map = {p["lesson_key"]: p for p in progress_items}
    quiz_items, _ = list_quiz_results(limit=200, offset=0)
    latest_quiz = quiz_items[0] if quiz_items else None
    avg_score = round(sum(q["score"] for q in quiz_items) / len(quiz_items)) if quiz_items else None

    audit = None
    try:
        audit = report_generator.get_latest_audit_summary()
    except Exception:
        audit = None
    audit_score = None
    failed_checks = []
    if audit and isinstance(audit, dict):
        a = audit.get("audit") or {}
        audit_score = a.get("score")
        failed_checks = [c["name"] for c in a.get("checks", []) if c.get("status") != "ok"]

    def status_for(key: str) -> str:
        p = progress_map.get(key)
        return p["status"] if p else "belum_mulai"

    modules = [
        {"key":"dasar-keamanan-jaringan","level":"pemula","title":"Dasar Keamanan Jaringan","description":"Kenali konsep IP, gateway, DNS, Wi-Fi aman, dan risiko dasar.","why":"Fondasi sebelum topik lanjutan."},
        {"key":"wifi-aman","level":"pemula","title":"Wi-Fi Aman di Rumah & Publik","description":"WPA2/WPA3, SSID palsu, hotspot publik, dan kebiasaan aman.","why":"Mencegah kesalahan umum pengguna."},
        {"key":"ancaman-jaringan","level":"menengah","title":"Ancaman Jaringan (Evil Twin/MITM/Phishing)","description":"Memahami pola serangan dan tanda bahaya.","why":"Membantu mengenali serangan di lab simulasi."},
        {"key":"monitoring-dan-audit","level":"menengah","title":"Monitoring & Audit Internal","description":"Membaca event, inspeksi pasif, dan hasil audit internal.","why":"Audit/monitoring menunjukkan area yang perlu diperbaiki."},
        {"key":"kriptografi-dasar","level":"lanjutan","title":"Kriptografi Dasar","description":"Enkripsi, hashing, tanda tangan digital, dan penggunaan nyata.","why":"Memahami perlindungan data dan integritas."},
        {"key":"respons-insiden","level":"lanjutan","title":"Respons Insiden Sederhana","description":"Langkah aman saat ada perangkat asing, DNS berubah, atau portal mencurigakan.","why":"Membantu tindakan cepat yang aman."},
    ]

    # rekomendasi berbasis hasil
    recommended = []
    if audit_score is None:
        recommended.append("dasar-keamanan-jaringan")
        recommended.append("monitoring-dan-audit")
    else:
        if audit_score < 70:
            recommended.extend(["monitoring-dan-audit","dasar-keamanan-jaringan"])
        if any("CSRF" in n or "cookie" in n.lower() for n in failed_checks):
            recommended.append("respons-insiden")
        if any("PCAP" in n or "File" in n for n in failed_checks):
            recommended.append("kriptografi-dasar")
    if latest_quiz and latest_quiz.get("score", 100) < 70:
        recommended.append("ancaman-jaringan")
    if avg_score is not None and avg_score >= 80:
        recommended.append("kriptografi-dasar")
    # dedup
    seen=set(); rec=[]
    for k in recommended:
        if k not in seen:
            seen.add(k); rec.append(k)
    if not rec:
        rec=["dasar-keamanan-jaringan","wifi-aman"]

    for m in modules:
        m["status"] = status_for(m["key"])
        m["recommended"] = m["key"] in rec

    completed = sum(1 for m in modules if m["status"] == "completed")
    return {
        "modules": modules,
        "recommended_keys": rec,
        "progress_summary": {"completed": completed, "total": len(modules), "percent": round(completed/len(modules)*100)},
        "based_on": {
            "latest_quiz_score": latest_quiz.get("score") if latest_quiz else None,
            "average_quiz_score": avg_score,
            "latest_audit_score": audit_score,
            "failed_checks": failed_checks[:5],
        },
        "note": "Jalur belajar bersifat edukatif dan tidak mengklaim sertifikasi keamanan.",
    }

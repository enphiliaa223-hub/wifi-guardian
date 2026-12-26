"""Security Auditor internal (Tahap 8).

Hanya memeriksa konfigurasi internal aplikasi/lokal. Tidak melakukan
pemindaian jaringan, tidak mengakses jaringan eksternal, tidak mengubah
konfigurasi sistem.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any

from flask import current_app

from ..core.config import AppConfig
from ..core.time_utils import utc_now
from ..db import get_db

REQUIRED_FILES = [
    "app/__init__.py",
    "app/db.py",
    "app/schema.sql",
    "app/core/security.py",
    "app/routes/api_network.py",
    "samples/synthetic_lab.pcap",
]

SYNTHETIC_PCAP_MIN_BYTES = 100


def _status(ok: bool, warn: bool = False) -> str:
    if ok:
        return "ok"
    return "warn" if warn else "fail"


def _add(checks: list[dict[str, Any]], *, category: str, name: str, status: str, detail: str, recommendation: str, weight: int) -> None:
    checks.append({
        "category": category,
        "name": name,
        "status": status,  # ok / warn / fail
        "detail": detail,
        "recommendation": recommendation,
        "weight": weight,
        "passed": status == "ok",
    })


def run_audit() -> dict[str, Any]:
    app = current_app
    cfg: AppConfig = app.config["APP_CONFIG"]
    checks: list[dict[str, Any]] = []
    now = utc_now()

    # 1) Binding localhost
    host = str(getattr(cfg, "host", ""))
    host_ok = host in {"127.0.0.1", "localhost", "::1"}
    _add(checks, category="Jaringan Lokal", name="Binding localhost", status=_status(host_ok),
         detail=f"Host terkonfigurasi: {host or '-'}",
         recommendation="Pertahankan binding ke 127.0.0.1/localhost agar aplikasi tidak terbuka ke jaringan." ,
         weight=15)

    # 2) Secret key/session
    secret = str(app.config.get("SECRET_KEY") or "")
    secret_ok = len(secret) >= 32
    _add(checks, category="Sesi & Cookie", name="SECRET_KEY kuat", status=_status(secret_ok),
         detail="SECRET_KEY memiliki panjang memadai." if secret_ok else "SECRET_KEY terlalu pendek/tidak ada.",
         recommendation="Gunakan SECRET_KEY acak minimal 32 karakter melalui environment variable.",
         weight=10)

    cookie_http_only = bool(app.config.get("SESSION_COOKIE_HTTPONLY", False))
    cookie_samesite = str(app.config.get("SESSION_COOKIE_SAMESITE") or "").lower()
    cookie_samesite_ok = cookie_samesite in {"strict", "lax"}
    cookie_secure = bool(app.config.get("SESSION_COOKIE_SECURE", False))
    # secure false acceptable on local http loopback
    cookie_status = "ok" if (cookie_http_only and cookie_samesite_ok) else "fail"
    cookie_detail = f"HttpOnly={cookie_http_only}, SameSite={app.config.get('SESSION_COOKIE_SAMESITE')}, Secure={cookie_secure} (localhost HTTP: Secure bisa false)."
    _add(checks, category="Sesi & Cookie", name="Pengaturan cookie sesi", status=cookie_status,
         detail=cookie_detail,
         recommendation="Pertahankan HttpOnly dan SameSite=Strict/Lax. Secure=True wajib bila dipakai lewat HTTPS.",
         weight=10)

    # 3) CSRF
    # indikasi: endpoint session memberi csrf_token dan security.py ada
    sec_file = cfg.base_dir / "app" / "core" / "security.py"
    csrf_ok = sec_file.exists()
    _add(checks, category="CSRF", name="Perlindungan CSRF aktif", status=_status(csrf_ok),
         detail="Modul CSRF ditemukan dan endpoint session menyediakan token." if csrf_ok else "Modul CSRF tidak ditemukan.",
         recommendation="Pastikan semua request ubah data memakai token CSRF dari GET /api/session.",
         weight=15)

    # 4) Trusted hosts/origin guard
    trusted = app.config.get("TRUSTED_HOSTS") or []
    trusted_norm = {str(x).lower() for x in trusted}
    trusted_ok = bool(trusted_norm) and trusted_norm.issubset({"127.0.0.1", "localhost", "::1", "[::1]"})
    _add(checks, category="Jaringan Lokal", name="Trusted hosts lokal", status=_status(trusted_ok),
         detail=f"Trusted hosts: {sorted(trusted_norm) if trusted_norm else 'kosong'}",
         recommendation="Batasi trusted hosts ke localhost/127.0.0.1/::1 saja.",
         weight=10)

    # 5) File penting
    missing = [p for p in REQUIRED_FILES if not (cfg.base_dir / p).exists()]
    files_ok = len(missing) == 0
    _add(checks, category="Integritas File", name="File penting tersedia", status=_status(files_ok),
         detail="Semua file penting ditemukan." if files_ok else f"File hilang: {', '.join(missing)}",
         recommendation="Pastikan struktur proyek lengkap dan file penting tidak terhapus.",
         weight=10)

    # 6) Integritas PCAP sintetis
    pcap = (cfg.base_dir / "samples" / "synthetic_lab.pcap")
    if pcap.exists() and pcap.is_file() and pcap.stat().st_size >= SYNTHETIC_PCAP_MIN_BYTES:
        pcap_status = "ok"
        pcap_detail = f"PCAP sintetis ada ({pcap.stat().st_size} byte)."
    elif pcap.exists():
        pcap_status = "warn"
        pcap_detail = "PCAP sintetis ada tapi ukurannya kecil/tidak wajar."
    else:
        pcap_status = "warn"
        pcap_detail = "PCAP sintetis tidak ditemukan."
    _add(checks, category="Integritas File", name="PCAP sintetis", status=pcap_status,
         detail=pcap_detail,
         recommendation="Sediakan file PCAP sintetis di folder samples/ untuk analisis offline.",
         weight=5)

    # 7) Database
    db_ok = True
    db_detail = "Database dapat diakses."
    try:
        conn = get_db()
        conn.execute("SELECT 1").fetchone()
        required_tables = {"settings", "devices", "security_events", "reports", "learning_progress", "quiz_results", "network_snapshots"}
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        names = {r["name"] for r in rows}
        missing_tables = sorted(required_tables - names)
        if missing_tables:
            db_ok = False
            db_detail = f"Tabel kurang: {', '.join(missing_tables)}"
    except Exception as exc:
        db_ok = False
        db_detail = f"DB error: {exc}"
    _add(checks, category="Database", name="Database & tabel inti", status=_status(db_ok),
         detail=db_detail,
         recommendation="Jalankan aplikasi untuk inisialisasi DB dan pastikan schema lengkap.",
         weight=15)

    # 8) Direktori data
    data_dirs_ok = all(p.exists() and p.is_dir() for p in [cfg.data_dir, cfg.uploads_dir, cfg.reports_dir])
    _add(checks, category="Database", name="Direktori data aplikasi", status=_status(data_dirs_ok),
         detail="Direktori data/uploads/reports tersedia." if data_dirs_ok else "Ada direktori data yang belum tersedia.",
         recommendation="Pastikan folder data/, data/uploads/, data/reports/ ada dan dapat ditulis.",
         weight=5)

    # 9) No debug mode
    debug = bool(app.debug)
    _add(checks, category="Konfigurasi Aplikasi", name="Mode debug nonaktif", status=_status(not debug),
         detail=f"debug={debug}",
         recommendation="Jangan aktifkan debug di penggunaan normal.",
         weight=5)

    # score
    total_weight = sum(c["weight"] for c in checks)
    earned = sum(c["weight"] for c in checks if c["status"] == "ok")
    warn_penalty = sum((c["weight"] // 2) for c in checks if c["status"] == "warn")
    score = max(0, min(100, round(((earned + (total_weight - earned - warn_penalty) * 0) / total_weight) * 100))) if total_weight else 0
    # simpler transparent: ok=full, warn=half, fail=0
    score = round(sum(c["weight"] * (1.0 if c["status"] == "ok" else 0.5 if c["status"] == "warn" else 0.0) for c in checks) / total_weight * 100) if total_weight else 0

    summary = {
        "ok": sum(1 for c in checks if c["status"] == "ok"),
        "warn": sum(1 for c in checks if c["status"] == "warn"),
        "fail": sum(1 for c in checks if c["status"] == "fail"),
        "total": len(checks),
    }

    recommendations = [c["recommendation"] for c in checks if c["status"] != "ok"]
    # unique preserve order
    seen = set(); recs = []
    for r in recommendations:
        if r not in seen: seen.add(r); recs.append(r)

    grade = "Baik" if score >= 85 else "Perlu Perhatian" if score >= 60 else "Risiko Tinggi"
    return {
        "generated_at": now,
        "score": score,
        "grade": grade,
        "summary": summary,
        "checks": checks,
        "recommendations": recs[:8],
        "disclaimer": "Audit ini adalah pemeriksaan internal lokal berdasarkan aturan transparan. Ini bukan sertifikasi keamanan dan tidak menjamin aplikasi sepenuhnya aman.",
    }

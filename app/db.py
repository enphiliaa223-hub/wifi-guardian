"""Koneksi, transaksi, dan inisialisasi database SQLite WiFi Guardian.

Semua query di seluruh aplikasi menggunakan placeholder ``?`` dan parameter
terpisah. Tidak ada nilai pengguna yang disisipkan langsung ke dalam SQL.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import click
from flask import Flask, current_app, g

from .core.constants import DEFAULT_SETTINGS
from .core.time_utils import utc_now

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SCHEMA_VERSION = 1


def connect_database(database_path: str | Path) -> sqlite3.Connection:
    """Membuka koneksi SQLite baru dengan row factory dan pragma aman."""

    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(str(path), timeout=5.0)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")
    return connection


def get_db() -> sqlite3.Connection:
    """Mengembalikan koneksi database untuk konteks aplikasi saat ini."""

    if "db" not in g:
        database = current_app.config.get("DATABASE")
        if not database:
            raise RuntimeError("Konfigurasi DATABASE belum ditetapkan.")
        g.db = connect_database(database)
    return g.db


def close_db(error: BaseException | None = None) -> None:
    """Menutup koneksi database pada akhir konteks aplikasi."""

    del error
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    """Konteks transaksi: commit jika sukses, rollback jika ada galat."""

    connection = get_db()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise


def init_db() -> None:
    """Membuat schema dan mengisi pengaturan bawaan jika belum ada."""

    connection = get_db()
    connection.execute("PRAGMA journal_mode = WAL")
    connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

    now = utc_now()
    connection.execute(
        "INSERT OR IGNORE INTO schema_migrations (version, applied_at) VALUES (?, ?)",
        (SCHEMA_VERSION, now),
    )

    for key, value in DEFAULT_SETTINGS.items():
        connection.execute(
            "INSERT OR IGNORE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
            (key, value, now),
        )

    connection.commit()


def init_app(app: Flask) -> None:
    """Mendaftarkan penutupan koneksi dan perintah CLI database."""

    app.teardown_appcontext(close_db)

    @app.cli.command("init-db")
    def init_db_command() -> None:
        """Inisialisasi atau lengkapi schema database SQLite."""

        init_db()
        click.echo("Database WiFi Guardian siap.")

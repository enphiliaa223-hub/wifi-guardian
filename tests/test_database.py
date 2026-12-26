"""Tes inisialisasi schema, constraint, dan integritas database SQLite."""

from __future__ import annotations

import sqlite3

import pytest

from app.core.constants import DEFAULT_SETTINGS, EVENT_TYPES
from app.core.errors import ValidationError
from app.db import get_db, init_db, transaction
from app.services import device_service, event_service, report_service

EXPECTED_TABLES = {
    "schema_migrations",
    "settings",
    "devices",
    "security_events",
    "reports",
    "learning_progress",
    "quiz_results",
    "network_snapshots",
}


def test_schema_creates_all_required_tables(app):
    with app.app_context():
        db = get_db()
        tables = {
            row["name"]
            for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        assert EXPECTED_TABLES <= tables
        assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_init_db_is_idempotent_and_seeds_defaults(app):
    with app.app_context():
        init_db()
        init_db()
        db = get_db()
        settings_count = db.execute("SELECT COUNT(*) AS n FROM settings").fetchone()["n"]
        migration_count = db.execute(
            "SELECT COUNT(*) AS n FROM schema_migrations"
        ).fetchone()["n"]

        assert settings_count == len(DEFAULT_SETTINGS)
        assert migration_count == 1

        values = {
            row["key"]: row["value"]
            for row in db.execute("SELECT key, value FROM settings").fetchall()
        }
        assert values["current_mode"] == "A"
        assert values["authorized_home_subnet"] == ""
        assert values["monitoring_enabled"] == "0"


def test_database_file_is_created_inside_data_dir(app, tmp_path):
    database_path = app.config["DATABASE"]
    assert database_path.startswith(str(tmp_path / "data"))
    assert database_path.endswith("wifi_guardian.db")
    assert (tmp_path / "data" / "wifi_guardian.db").is_file()


def test_schema_check_constraint_rejects_invalid_device_status(app):
    with app.app_context():
        db = get_db()
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                """
                INSERT INTO devices (
                    device_key, ip, device_type, source, status,
                    first_seen, last_seen, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "ip:192.168.1.99",
                    "192.168.1.99",
                    "phone",
                    "manual",
                    "tidur",
                    "2026-01-01T00:00:00Z",
                    "2026-01-01T00:00:00Z",
                    "2026-01-01T00:00:00Z",
                    "2026-01-01T00:00:00Z",
                ),
            )
        db.rollback()


def test_deleting_device_keeps_event_history_with_null_reference(app):
    with app.app_context():
        device = device_service.create_device(
            mac="AA:BB:CC:DD:EE:01", ip="192.168.1.10", label="Laptop Uji"
        )
        events, _ = event_service.list_events(event_type="device_appeared")
        assert len(events) == 1
        appeared_event_id = events[0]["id"]
        assert events[0]["related_device_id"] == device["id"]

        device_service.delete_device(device["id"])
        old_event = event_service.get_event(appeared_event_id)
        assert old_event["related_device_id"] is None

        removed_events, _ = event_service.list_events(event_type="device_removed")
        assert len(removed_events) == 1
        assert removed_events[0]["related_device_id"] is None
        assert removed_events[0]["metadata"]["device_id"] == device["id"]


def test_transaction_rolls_back_on_error(app):
    with app.app_context():
        with pytest.raises(RuntimeError):
            with transaction() as db:
                db.execute(
                    "UPDATE settings SET value = ?, updated_at = ? WHERE key = ?",
                    ("B", "2026-01-01T00:00:00Z", "current_mode"),
                )
                raise RuntimeError("gagal buatan")

        row = get_db().execute(
            "SELECT value FROM settings WHERE key = ?", ("current_mode",)
        ).fetchone()
        assert row["value"] == "A"


def test_internal_event_service_validates_event_type_and_metadata(app):
    with app.app_context():
        with pytest.raises(ValueError):
            event_service.record_event(
                event_type="tidak_dikenal",
                severity="info",
                title="Uji",
                message="Uji",
            )
        with pytest.raises(ValueError):
            event_service.record_event(
                event_type="security_warning",
                severity="fatal",
                title="Uji",
                message="Uji",
            )
        with pytest.raises(ValueError):
            event_service.record_event(
                event_type="security_warning",
                severity="info",
                title="Uji",
                message="Uji",
                metadata={"besar": "x" * 3000},
            )
        assert "security_warning" in EVENT_TYPES


def test_report_service_validation_errors(app):
    with app.app_context():
        invalid_payloads = [
            {"title": "", "report_format": "html"},
            {"title": "x" * 161, "report_format": "html"},
            {"title": "Laporan", "report_format": "docx"},
            {"title": "Laporan", "report_format": "pdf", "report_type": "lain"},
            {"title": "Laporan", "report_format": "pdf", "summary": "x" * 1001},
            {"title": "Laporan", "report_format": "pdf", "overall_score": 101},
            {"title": "Laporan", "report_format": "pdf", "overall_score": True},
            {"title": "Laporan", "report_format": "pdf", "file_name": "../rahasia.pdf"},
            {"title": "Laporan", "report_format": "pdf", "file_name": "folder/laporan.pdf"},
            {"title": "Laporan", "report_format": "pdf", "file_name": "laporan..pdf"},
            {"title": "Laporan", "report_format": "pdf", "file_name": "laporan spasi.pdf"},
        ]
        for payload in invalid_payloads:
            with pytest.raises(ValidationError):
                report_service.create_report(**payload)

        assert report_service.list_reports()[1] == 0

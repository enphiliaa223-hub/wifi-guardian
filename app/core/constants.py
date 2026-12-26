"""Konstanta bersama untuk backend WiFi Guardian.

Nilai di sini menjadi sumber kebenaran tunggal untuk pilihan yang juga
dibatasi oleh schema SQLite dan validasi API.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Pengaturan aplikasi (tabel settings)
# ---------------------------------------------------------------------------

DEFAULT_SETTINGS: dict[str, str] = {
    "current_mode": "A",
    "mode_confirmed_at": "",
    "authorized_home_subnet": "",
    "authorized_at": "",
    "discovery_confirmed_at": "",
    "monitoring_enabled": "0",
}

# ---------------------------------------------------------------------------
# Perangkat (tabel devices)
# ---------------------------------------------------------------------------

DEVICE_TYPES: tuple[str, ...] = (
    "unknown",
    "router",
    "computer",
    "laptop",
    "phone",
    "tablet",
    "printer",
    "tv",
    "iot",
    "server",
    "guest",
)
DEVICE_STATUSES: tuple[str, ...] = ("online", "offline", "unknown")
DEVICE_SOURCES: tuple[str, ...] = ("passive", "active", "manual")

# ---------------------------------------------------------------------------
# Security events (tabel security_events)
# ---------------------------------------------------------------------------

EVENT_TYPES: tuple[str, ...] = (
    "mode_changed",
    "network_scope_authorized",
    "network_scope_revoked",
    "device_appeared",
    "device_disappeared",
    "device_updated",
    "device_removed",
    "interface_changed",
    "gateway_changed",
    "dns_changed",
    "connection_lost",
    "connection_restored",
    "security_warning",
    "report_generated",
)
EVENT_SEVERITIES: tuple[str, ...] = ("info", "warning", "critical")

# ---------------------------------------------------------------------------
# Laporan (tabel reports)
# ---------------------------------------------------------------------------

REPORT_TYPES: tuple[str, ...] = ("security_assessment", "educational")
REPORT_FORMATS: tuple[str, ...] = ("html", "pdf")
REPORT_STATUSES: tuple[str, ...] = ("generated", "failed")

# ---------------------------------------------------------------------------
# Pembelajaran dan kuis (tabel learning_progress, quiz_results)
# ---------------------------------------------------------------------------

LEARNING_LEVELS: tuple[int, ...] = (1, 2, 3, 4, 5)
LEARNING_STATUSES: tuple[str, ...] = ("in_progress", "completed")
QUIZ_PASS_SCORE = 70
MAX_QUIZ_TOTAL = 100

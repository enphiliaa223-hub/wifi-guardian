"""Konfigurasi aplikasi WiFi Guardian.

Nilai bawaan dibuat aman: server hanya mendengarkan di loopback
(127.0.0.1:5000). Konfigurasi ini tidak membuat direktori atau menyentuh
jaringan saat diimpor.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from .validators import MAX_ACTIVE_DISCOVERY_HOSTS

APP_NAME = "WiFi Guardian"
APP_TAGLINE = "Advanced Network Security Lab"

# Akar proyek: .../project_linux (dua tingkat di atas app/core/config.py).
BASE_DIR = Path(__file__).resolve().parents[2]

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 5000
MIN_PORT = 1024
MAX_PORT = 65535
DEFAULT_MAX_PCAP_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MiB
DEFAULT_MONITOR_INTERVAL_SECONDS = 30


class ConfigError(ValueError):
    """Konfigurasi aplikasi tidak valid atau melanggar batas keselamatan."""


def _env_int(
    env: Mapping[str, str],
    key: str,
    default: int,
    *,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int:
    raw = env.get(key)
    if raw is None or not str(raw).strip():
        return default

    try:
        value = int(str(raw).strip())
    except ValueError as exc:
        raise ConfigError(f"Nilai {key} harus berupa bilangan bulat.") from exc

    if minimum is not None and value < minimum:
        raise ConfigError(f"Nilai {key} minimal {minimum}.")
    if maximum is not None and value > maximum:
        raise ConfigError(f"Nilai {key} maksimal {maximum}.")
    return value


@dataclass(frozen=True)
class AppConfig:
    """Konfigurasi aplikasi yang sudah tervalidasi."""

    base_dir: Path = BASE_DIR
    data_dir: Path = BASE_DIR / "data"
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    max_pcap_upload_bytes: int = DEFAULT_MAX_PCAP_UPLOAD_BYTES
    monitor_interval_seconds: int = DEFAULT_MONITOR_INTERVAL_SECONDS
    active_discovery_max_hosts: int = MAX_ACTIVE_DISCOVERY_HOSTS

    def __post_init__(self) -> None:
        normalized_host = str(self.host).strip().lower()
        if normalized_host not in LOOPBACK_HOSTS:
            raise ConfigError(
                "Demi keamanan, WiFi Guardian hanya boleh mendengarkan di "
                "alamat loopback (127.0.0.1, localhost, atau ::1)."
            )

        if (
            isinstance(self.port, bool)
            or not isinstance(self.port, int)
            or not MIN_PORT <= self.port <= MAX_PORT
        ):
            raise ConfigError(
                f"Port harus berupa bilangan bulat antara {MIN_PORT} dan {MAX_PORT}."
            )

        if (
            isinstance(self.max_pcap_upload_bytes, bool)
            or not isinstance(self.max_pcap_upload_bytes, int)
            or self.max_pcap_upload_bytes <= 0
        ):
            raise ConfigError("Batas unggahan PCAP harus berupa bilangan positif.")

        if (
            isinstance(self.monitor_interval_seconds, bool)
            or not isinstance(self.monitor_interval_seconds, int)
            or self.monitor_interval_seconds <= 0
        ):
            raise ConfigError("Interval pemantauan harus berupa bilangan positif.")

        if (
            isinstance(self.active_discovery_max_hosts, bool)
            or not isinstance(self.active_discovery_max_hosts, int)
            or not 2 <= self.active_discovery_max_hosts <= 1024
        ):
            raise ConfigError(
                "Batas alamat pemindaian aktif harus antara 2 dan 1024."
            )

        object.__setattr__(self, "host", normalized_host)
        object.__setattr__(self, "base_dir", Path(self.base_dir).expanduser().resolve())
        object.__setattr__(self, "data_dir", Path(self.data_dir).expanduser().resolve())

    @property
    def database_path(self) -> Path:
        return self.data_dir / "wifi_guardian.db"

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def reports_dir(self) -> Path:
        return self.data_dir / "reports"

    @property
    def templates_dir(self) -> Path:
        return self.base_dir / "app" / "templates"

    @property
    def static_dir(self) -> Path:
        return self.base_dir / "app" / "static"

    @property
    def chart_js_path(self) -> Path:
        return self.static_dir / "vendor" / "chart.js" / "chart.umd.js"

    @property
    def runtime_dirs(self) -> tuple[Path, ...]:
        return (self.data_dir, self.uploads_dir, self.reports_dir)

    def ensure_runtime_dirs(self) -> tuple[Path, ...]:
        """Membuat direktori runtime proyek; tidak menyentuh lokasi sistem."""

        for directory in self.runtime_dirs:
            directory.mkdir(parents=True, exist_ok=True)
        return self.runtime_dirs

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "AppConfig":
        """Membangun konfigurasi dari variabel lingkungan terbatas."""

        source = os.environ if env is None else env

        base_dir = Path(
            source.get("WIFI_GUARDIAN_BASE_DIR") or BASE_DIR
        ).expanduser().resolve()
        data_dir = Path(
            source.get("WIFI_GUARDIAN_DATA_DIR") or (base_dir / "data")
        ).expanduser().resolve()

        host = (source.get("WIFI_GUARDIAN_HOST") or DEFAULT_HOST).strip()
        port = _env_int(
            source,
            "WIFI_GUARDIAN_PORT",
            DEFAULT_PORT,
            minimum=MIN_PORT,
            maximum=MAX_PORT,
        )
        monitor_interval = _env_int(
            source,
            "WIFI_GUARDIAN_MONITOR_INTERVAL_SECONDS",
            DEFAULT_MONITOR_INTERVAL_SECONDS,
            minimum=1,
        )

        return cls(
            base_dir=base_dir,
            data_dir=data_dir,
            host=host,
            port=port,
            monitor_interval_seconds=monitor_interval,
        )

"""Pemeriksaan dasar WiFi Guardian tanpa server dan tanpa akses jaringan.

Dijalankan melalui ``python3 run.py --check`` atau ``./install.sh --check``.
Pemeriksaan ini hanya membaca kondisi proyek dan lingkungan Python lokal.
"""

from __future__ import annotations

import importlib.metadata
import importlib.util
import os
import platform
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from app import __version__
from app.core.config import AppConfig, ConfigError
from app.core.modes import Mode, SafetyGuard

MIN_PYTHON = (3, 10)

# (nama tampilan, nama modul impor, nama distribusi untuk metadata versi)
DEPENDENCIES: tuple[tuple[str, str, str], ...] = (
    ("Flask", "flask", "flask"),
    ("Scapy", "scapy", "scapy"),
    ("cryptography", "cryptography", "cryptography"),
    ("WeasyPrint", "weasyprint", "weasyprint"),
    ("pytest", "pytest", "pytest"),
)


@dataclass(frozen=True, slots=True)
class CheckResult:
    name: str
    ok: bool
    detail: str


def _dependency_checks() -> list[CheckResult]:
    results: list[CheckResult] = []

    for label, module_name, distribution_name in DEPENDENCIES:
        try:
            available = importlib.util.find_spec(module_name) is not None
        except (ImportError, ValueError):
            available = False

        if not available:
            results.append(
                CheckResult(label, False, "tidak terpasang (lihat ./install.sh)")
            )
            continue

        try:
            version = importlib.metadata.version(distribution_name)
        except importlib.metadata.PackageNotFoundError:
            version = "versi tidak diketahui"

        results.append(CheckResult(label, True, f"terpasang {version}"))

    return results


def run_checks(config: AppConfig | None = None) -> list[CheckResult]:
    """Menjalankan seluruh pemeriksaan dasar dan mengembalikan hasilnya."""

    cfg = config or AppConfig.from_env()
    results: list[CheckResult] = []

    python_version = platform.python_version()
    results.append(
        CheckResult(
            "Python",
            sys.version_info >= MIN_PYTHON,
            f"{python_version} (minimal {MIN_PYTHON[0]}.{MIN_PYTHON[1]})",
        )
    )

    results.extend(_dependency_checks())

    base = cfg.base_dir
    expected_dirs = {
        "app/templates": base / "app" / "templates",
        "app/static/css": base / "app" / "static" / "css",
        "app/static/js": base / "app" / "static" / "js",
        "app/static/img": base / "app" / "static" / "img",
        "app/static/vendor/chart.js": base / "app" / "static" / "vendor" / "chart.js",
        "app/services": base / "app" / "services",
        "app/labs": base / "app" / "labs",
        "app/routes": base / "app" / "routes",
        "samples": base / "samples",
        "tests": base / "tests",
        "docs": base / "docs",
        "data": base / "data",
        "data/uploads": base / "data" / "uploads",
        "data/reports": base / "data" / "reports",
    }
    missing_dirs = [
        label for label, path in expected_dirs.items() if not path.is_dir()
    ]
    results.append(
        CheckResult(
            "Struktur direktori proyek",
            not missing_dirs,
            "lengkap"
            if not missing_dirs
            else "belum ada: " + ", ".join(missing_dirs),
        )
    )

    backend_files = {
        "factory aplikasi": base / "app" / "__init__.py",
        "schema SQLite": base / "app" / "schema.sql",
        "modul database": base / "app" / "db.py",
        "API sistem": base / "app" / "routes" / "api_system.py",
        "API perangkat": base / "app" / "routes" / "api_devices.py",
        "API event": base / "app" / "routes" / "api_events.py",
        "API pembelajaran": base / "app" / "routes" / "api_learning.py",
        "API jaringan": base / "app" / "routes" / "api_network.py",
        "API lab serangan": base / "app" / "routes" / "api_labs.py",
        "API crypto/PCAP": base / "app" / "routes" / "api_crypto.py",
        "API laporan": base / "app" / "routes" / "api_reports.py",
        "inspeksi jaringan pasif": base / "app" / "services" / "network_inspector.py",
        "service crypto/PCAP": base / "app" / "services" / "crypto_pcap_service.py",
        "service lab serangan": base / "app" / "services" / "lab_service.py",
        "service report generator": base / "app" / "services" / "report_generator.py",
        "service security auditor": base / "app" / "services" / "security_auditor.py",
    }
    missing_backend = [
        label for label, path in backend_files.items() if not path.is_file()
    ]
    results.append(
        CheckResult(
            "Berkas backend inti",
            not missing_backend,
            "lengkap (factory, database, schema, API, inspeksi jaringan pasif)"
            if not missing_backend
            else "belum ada: " + ", ".join(missing_backend),
        )
    )

    frontend_files = {
        "template dasar": base / "app" / "templates" / "base.html",
        "halaman dashboard": base / "app" / "templates" / "dashboard.html",
        "halaman perangkat": base / "app" / "templates" / "devices.html",
        "halaman jaringan": base / "app" / "templates" / "network.html",
        "halaman peristiwa": base / "app" / "templates" / "events.html",
        "halaman pembelajaran": base / "app" / "templates" / "learning.html",
        "halaman laporan": base / "app" / "templates" / "reports.html",
        "halaman pengaturan": base / "app" / "templates" / "settings.html",
        "halaman lab serangan": base / "app" / "templates" / "labs.html",
        "halaman crypto/PCAP": base / "app" / "templates" / "crypto.html",
        "stylesheet utama": base / "app" / "static" / "css" / "app.css",
        "JavaScript inti": base / "app" / "static" / "js" / "app.js",
        "perender topologi": base / "app" / "static" / "js" / "topology.js",
        "JavaScript dashboard": base / "app" / "static" / "js" / "dashboard.js",
        "JavaScript perangkat": base / "app" / "static" / "js" / "devices.js",
        "JavaScript jaringan": base / "app" / "static" / "js" / "network.js",
        "JavaScript peristiwa": base / "app" / "static" / "js" / "events.js",
        "JavaScript pembelajaran": base / "app" / "static" / "js" / "learning.js",
        "JavaScript laporan": base / "app" / "static" / "js" / "reports.js",
        "JavaScript pengaturan": base / "app" / "static" / "js" / "settings.js",
        "JavaScript lab serangan": base / "app" / "static" / "js" / "labs.js",
        "JavaScript crypto/PCAP": base / "app" / "static" / "js" / "crypto.js",
        "favicon lokal": base / "app" / "static" / "img" / "favicon.svg",
        "route halaman web": base / "app" / "routes" / "web.py",
    }
    missing_frontend = [
        label for label, path in frontend_files.items() if not path.is_file()
    ]
    results.append(
        CheckResult(
            "Berkas antarmuka web",
            not missing_frontend,
            "lengkap (template, CSS, modul JS, favicon, route web)"
            if not missing_frontend
            else "belum ada: " + ", ".join(missing_frontend),
        )
    )

    chart_path = cfg.chart_js_path
    chart_detail = ""
    chart_ok = False
    if chart_path.is_file():
        try:
            header = chart_path.read_text(encoding="utf-8", errors="replace")[:512]
        except OSError as exc:
            chart_detail = f"tidak dapat dibaca: {exc}"
        else:
            match = re.search(r"Chart\.js v[\d.]+", header)
            if match:
                chart_ok = True
                chart_detail = f"Chart.js lokal {match.group(0).split()[-1]}"
            else:
                chart_detail = "file ada, tetapi penanda versi Chart.js tidak ditemukan"
    else:
        chart_detail = f"tidak ditemukan di {chart_path.relative_to(base)}"

    results.append(CheckResult("Chart.js lokal", chart_ok, chart_detail))

    unwritable = [
        str(path.relative_to(base))
        for path in cfg.runtime_dirs
        if not (path.is_dir() and os.access(path, os.W_OK))
    ]
    results.append(
        CheckResult(
            "Direktori runtime dapat ditulis",
            not unwritable,
            "data, data/uploads, data/reports siap"
            if not unwritable
            else "tidak dapat ditulis: " + ", ".join(unwritable),
        )
    )

    loopback_ok = False
    try:
        AppConfig(base_dir=cfg.base_dir, data_dir=cfg.data_dir)
        try:
            AppConfig(
                base_dir=cfg.base_dir,
                data_dir=cfg.data_dir,
                host="0.0.0.0",
            )
        except ConfigError:
            loopback_ok = True
            loopback_detail = "hanya loopback yang diizinkan; 0.0.0.0 ditolak"
        else:
            loopback_detail = "host non-loopback tidak ditolak"
    except ConfigError as exc:
        loopback_detail = f"konfigurasi default tidak valid: {exc}"

    results.append(CheckResult("Penjaga host loopback", loopback_ok, loopback_detail))

    try:
        education_denied = not SafetyGuard.can_inspect_network(Mode.EDUCATION).allowed
        home_allowed = SafetyGuard.can_inspect_network(Mode.HOME_DEFENSE).allowed
        lab_allowed = SafetyGuard.can_open_isolated_lab(
            Mode.ISOLATED_SIMULATION
        ).allowed
        active_allowed = SafetyGuard.can_run_active_discovery(
            Mode.HOME_DEFENSE,
            "192.168.1.0/24",
            user_confirmed=True,
            interface_subnet="192.168.1.0/24",
        ).allowed
        unconfirmed_denied = not SafetyGuard.can_run_active_discovery(
            Mode.HOME_DEFENSE,
            "192.168.1.0/24",
            user_confirmed=False,
            interface_subnet="192.168.1.0/24",
        ).allowed
        outside_denied = not SafetyGuard.can_run_active_discovery(
            Mode.HOME_DEFENSE,
            "192.168.2.0/24",
            user_confirmed=True,
            interface_subnet="192.168.1.0/24",
        ).allowed
        public_denied = not SafetyGuard.can_run_active_discovery(
            Mode.HOME_DEFENSE,
            "8.8.8.0/24",
            user_confirmed=True,
        ).allowed
        guard_ok = all(
            (
                education_denied,
                home_allowed,
                lab_allowed,
                active_allowed,
                unconfirmed_denied,
                outside_denied,
                public_denied,
            )
        )
        guard_detail = (
            "mode A/B/C, konfirmasi, subnet lokal, dan penolakan subnet publik aktif"
            if guard_ok
            else "satu atau lebih aturan izin tidak berperilaku sesuai harapan"
        )
    except Exception as exc:  # pragma: no cover - jaring pengaman pemeriksaan
        guard_ok = False
        guard_detail = f"galat tak terduga: {exc}"

    results.append(CheckResult("Penjaga keselamatan mode & subnet", guard_ok, guard_detail))

    return results


def run_selfcheck(config: AppConfig | None = None) -> int:
    """Mencetak laporan pemeriksaan dasar dan mengembalikan kode keluar."""

    results = run_checks(config)
    passed = sum(1 for result in results if result.ok)
    total = len(results)

    print(f"WiFi Guardian {__version__} — Pemeriksaan Dasar")
    print("=" * 52)
    for result in results:
        status = "OK" if result.ok else "GAGAL"
        print(f"[{status:5}] {result.name}: {result.detail}")

    print("-" * 52)
    print(f"Hasil: {passed}/{total} pemeriksaan lulus.")

    if passed == total:
        print("Tahap 8 selesai: security auditor, report generator, dan learning path WiFi Guardian siap.")
        print("Jalankan ./start.sh untuk membuka server di http://127.0.0.1:5000.")
        return 0

    print("Perbaiki pemeriksaan yang GAGAL sebelum melanjutkan.")
    return 1

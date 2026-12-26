"""Tes struktur proyek dan pemeriksaan dasar (Tahap 2–4)."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = (
    ".gitignore",
    "README.md",
    "requirements.txt",
    "install.sh",
    "start.sh",
    "run.py",
    "app/__init__.py",
    "app/schema.sql",
    "app/db.py",
    "app/core/__init__.py",
    "app/core/config.py",
    "app/core/constants.py",
    "app/core/errors.py",
    "app/core/input_validation.py",
    "app/core/modes.py",
    "app/core/security.py",
    "app/core/selfcheck.py",
    "app/core/time_utils.py",
    "app/core/validators.py",
    "app/services/__init__.py",
    "app/services/crypto_pcap_service.py",
    "app/services/device_service.py",
    "app/services/event_service.py",
    "app/services/learning_service.py",
    "app/services/lab_service.py",
    "app/services/mode_service.py",
    "app/services/network_inspector.py",
    "app/services/report_generator.py",
    "app/services/report_service.py",
    "app/services/security_auditor.py",
    "app/services/settings_service.py",
    "app/labs/__init__.py",
    "app/routes/__init__.py",
    "app/routes/api_crypto.py",
    "app/routes/api_devices.py",
    "app/routes/api_events.py",
    "app/routes/api_labs.py",
    "app/routes/api_learning.py",
    "app/routes/api_network.py",
    "app/routes/api_reports.py",
    "app/routes/api_system.py",
    "app/routes/web.py",
    "app/templates/.gitkeep",
    "app/templates/base.html",
    "app/templates/crypto.html",
    "app/templates/dashboard.html",
    "app/templates/devices.html",
    "app/templates/network.html",
    "app/templates/events.html",
    "app/templates/labs.html",
    "app/templates/learning.html",
    "app/templates/reports.html",
    "app/templates/settings.html",
    "app/static/css/.gitkeep",
    "app/static/css/app.css",
    "app/static/js/.gitkeep",
    "app/static/js/app.js",
    "app/static/js/crypto.js",
    "app/static/js/topology.js",
    "app/static/js/dashboard.js",
    "app/static/js/devices.js",
    "app/static/js/network.js",
    "app/static/js/events.js",
    "app/static/js/labs.js",
    "app/static/js/learning.js",
    "app/static/js/reports.js",
    "app/static/js/settings.js",
    "app/static/img/.gitkeep",
    "app/static/img/favicon.svg",
    "app/static/vendor/chart.js/chart.umd.js",
    "app/static/vendor/chart.js/LICENSE.md",
    "samples/README.md",
    "docs/README.md",
    "tests/__init__.py",
    "tests/test_phase2_structure.py",
    "tests/test_safety_core.py",
    "data/.gitkeep",
    "data/uploads/.gitkeep",
    "data/reports/.gitkeep",
)

REQUIRED_DIRS = (
    "app/templates",
    "app/static/css",
    "app/static/js",
    "app/static/img",
    "app/static/vendor/chart.js",
    "app/services",
    "app/labs",
    "app/routes",
    "samples",
    "docs",
    "tests",
    "data",
    "data/uploads",
    "data/reports",
)


@pytest.mark.parametrize("relative_path", REQUIRED_FILES)
def test_required_file_exists(relative_path):
    assert (ROOT / relative_path).is_file(), f"Berkas hilang: {relative_path}"


@pytest.mark.parametrize("relative_path", REQUIRED_DIRS)
def test_required_directory_exists(relative_path):
    assert (ROOT / relative_path).is_dir(), f"Folder hilang: {relative_path}"


def test_shell_scripts_are_executable():
    for name in ("install.sh", "start.sh"):
        script = ROOT / name
        assert os.access(script, os.X_OK), f"{name} tidak dapat dieksekusi"


def test_requirements_lists_core_dependencies():
    content = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    for package in ("Flask", "scapy", "cryptography", "WeasyPrint", "pytest"):
        assert package in content


def test_chartjs_is_vendored_locally_with_version_marker():
    chart = ROOT / "app" / "static" / "vendor" / "chart.js" / "chart.umd.js"
    header = chart.read_text(encoding="utf-8", errors="replace")[:512]
    assert re.search(r"Chart\.js v4\.\d+\.\d+", header)
    assert chart.stat().st_size > 100_000


@pytest.mark.parametrize("name", ["install.sh", "start.sh"])
def test_shell_script_syntax_is_valid(name):
    result = subprocess.run(
        ["bash", "-n", str(ROOT / name)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("name", ["install.sh", "start.sh"])
def test_shell_script_help_works(name):
    result = subprocess.run(
        [str(ROOT / name), "--help"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stderr
    assert "Penggunaan" in result.stdout


def test_basic_check_command_succeeds():
    result = subprocess.run(
        [sys.executable, str(ROOT / "run.py"), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "pemeriksaan lulus" in result.stdout
    assert "[GAGAL]" not in result.stdout


def test_default_install_check_does_not_offer_package_install_output():
    result = subprocess.run(
        [str(ROOT / "install.sh"), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Paket sistem yang akan dipasang" not in result.stdout
    assert "pemeriksaan lulus" in result.stdout


def test_start_check_runs_without_starting_server():
    result = subprocess.run(
        [str(ROOT / "start.sh"), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Tahap 8 selesai: security auditor, report generator, dan learning path WiFi Guardian siap." in result.stdout


def test_run_help_lists_check_option():
    result = subprocess.run(
        [sys.executable, str(ROOT / "run.py"), "--help"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stderr
    assert "--check" in result.stdout

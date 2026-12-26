"""Tes antarmuka web Tahap 4: halaman, aset statis, CSP, dan struktur UI."""

from __future__ import annotations

import re

import pytest

from app.core.config import APP_NAME

PAGE_CASES = (
    (
        "/",
        "dashboard",
        ("topology.js", "dashboard.js"),
        (
            "Dashboard Keamanan",
            "Statistik utama",
            "Status Keamanan",
            "Peristiwa Terbaru",
            "Topologi Jaringan",
        ),
    ),
    (
        "/dashboard",
        "dashboard",
        ("topology.js", "dashboard.js"),
        ("Dashboard Keamanan", "Komposisi Peristiwa", "Aktivitas 7 Hari Terakhir"),
    ),
    (
        "/devices",
        "devices",
        ("topology.js", "devices.js"),
        ("Inventaris Perangkat", "Daftar Perangkat", "Mode B", "Tambah Perangkat"),
    ),
    (
        "/network",
        "network",
        ("topology.js", "network.js"),
        (
            "Inspeksi Jaringan Lokal (Pasif)",
            "Monitoring Pasif &amp; Cakupan",
            "Peta Topologi Perangkat",
            "Otorisasi Subnet",
        ),
    ),
    (
        "/events",
        "events",
        ("events.js",),
        ("Peristiwa Keamanan", "Riwayat Peristiwa", "Filter peristiwa"),
    ),
    (
        "/learning",
        "learning",
        ("learning.js",),
        (
            "Pembelajaran",
            "Jalur Belajar",
            "Progres Materi",
            "Hasil Kuis",
            "Catat Hasil Kuis",
        ),
    ),
    (
        "/reports",
        "reports",
        ("reports.js",),
        ("Laporan Keamanan", "Daftar Laporan", "Buat Laporan PDF"),
    ),
    (
        "/labs",
        "labs",
        ("labs.js",),
        ("Laboratorium Kesadaran Serangan", "Simulasi Evil Twin", "Simulasi Man-in-the-Middle (MITM)", "Portal Login Palsu", "Laboratorium Wi-Fi Publik", "Kuis Keamanan"),
    ),
    (
        "/crypto",
        "crypto",
        ("crypto.js",),
        ("Crypto Lab &amp; Analisis PCAP Offline", "Lab Enkripsi (Dummy)", "Lab Hashing (SHA-256)", "Lab Tanda Tangan Digital", "Analisis PCAP Offline"),
    ),
    (
        "/settings",
        "settings",
        ("settings.js",),
        (
            "Pilih Mode Keselamatan",
            "Izin Mode Aktif",
            "Cakupan Jaringan",
            "Keamanan Aplikasi",
            "Batas Keselamatan Tetap",
        ),
    ),
)

STATIC_ASSETS = (
    ("/static/css/app.css", 10_000, ".mode-card"),
    ("/static/img/favicon.svg", 100, "<svg"),
    ("/static/js/app.js", 5_000, "window.WG"),
    ("/static/js/topology.js", 2_000, "renderTopology"),
    ("/static/js/dashboard.js", 2_000, "chart-severity"),
    ("/static/js/devices.js", 2_000, "device-form"),
    ("/static/js/network.js", 2_000, "scope-form"),
    ("/static/js/events.js", 2_000, "events-list"),
    ("/static/js/learning.js", 2_000, "quiz-form"),
    ("/static/js/reports.js", 2_000, "reports-table-body"),
    ("/static/js/settings.js", 2_000, "settings-mode-banner"),
    (
        "/static/vendor/chart.js/chart.umd.js",
        100_000,
        "Chart.js",
    ),
)

NAV_LINKS = (
    "/dashboard",
    "/devices",
    "/network",
    "/events",
    "/learning",
    "/reports",
    "/settings",
)


@pytest.mark.parametrize(
    ("path", "active_page", "page_scripts", "expected_texts"),
    PAGE_CASES,
    ids=[case[0] for case in PAGE_CASES],
)
def test_page_renders_html_with_indonesian_ui_and_external_scripts(
    client, path, active_page, page_scripts, expected_texts
):
    response = client.get(path)
    assert response.status_code == 200
    assert response.content_type.startswith("text/html")

    html = response.get_data(as_text=True)
    assert '<meta charset="utf-8">' in html
    assert '<html lang="id">' in html
    assert f'data-page="{active_page}"' in html
    assert APP_NAME in html
    assert "Advanced Network Security Lab" in html
    assert "Loopback saja" in html

    for expected in expected_texts:
        assert expected in html, f"Teks '{expected}' hilang dari {path}"

    for link in NAV_LINKS:
        assert f'href="{link}"' in html
    assert 'aria-current="page"' in html

    for dialog_id in (
        "mode-dialog",
        "confirm-dialog",
        "detail-dialog",
        "toast-region",
        "sidebar",
        "main-content",
    ):
        assert f'id="{dialog_id}"' in html

    assert 'id="icon-shield"' in html
    assert 'id="icon-dashboard"' in html

    # Semua skrip eksternal dan lokal: Chart.js -> app.js -> skrip halaman.
    script_tags = list(
        re.finditer(r"<script\b([^>]*)>(.*?)</script>", html, re.DOTALL | re.IGNORECASE)
    )
    assert len(script_tags) >= 3
    for tag in script_tags:
        attrs, body = tag.group(1), tag.group(2)
        assert 'src="/static/' in attrs
        assert "http://" not in attrs and "https://" not in attrs
        assert body.strip() == "", f"Skrip inline tidak diizinkan di {path}"
    assert "vendor/chart.js/chart.umd.js" in html
    assert "/static/js/app.js" in html
    for script_name in page_scripts:
        assert f"/static/js/{script_name}" in html

    assert html.index("vendor/chart.js/chart.umd.js") < html.index("/static/js/app.js")
    previous_index = html.index("/static/js/app.js")
    for script_name in page_scripts:
        current_index = html.index(f"/static/js/{script_name}")
        assert current_index > previous_index
        previous_index = current_index

    # Tidak ada atribut event handler inline (kompatibel dengan CSP script-src 'self').
    assert re.search(r"<[^>]+\son[a-z]+\s*=", html, re.IGNORECASE) is None


@pytest.mark.parametrize(
    ("asset_path", "minimum_size", "marker"),
    STATIC_ASSETS,
    ids=[asset[0] for asset in STATIC_ASSETS],
)
def test_static_assets_are_served_locally(client, asset_path, minimum_size, marker):
    response = client.get(asset_path)
    assert response.status_code == 200
    payload = response.get_data()
    assert len(payload) >= minimum_size
    assert marker in payload.decode("utf-8", errors="replace")


def test_chart_js_vendor_bundle_is_local_version_4(client):
    response = client.get("/static/vendor/chart.js/chart.umd.js")
    assert response.status_code == 200
    text = response.get_data(as_text=True)
    assert re.search(r"Chart\.js v4\.\d+\.\d+", text[:512])


def test_all_page_scripts_are_linked_from_their_pages(client):
    dashboard = client.get("/").get_data(as_text=True)
    assert "/static/js/topology.js" in dashboard
    assert "/static/js/dashboard.js" in dashboard

    devices = client.get("/devices").get_data(as_text=True)
    assert "/static/js/topology.js" in devices
    assert "/static/js/devices.js" in devices

    network = client.get("/network").get_data(as_text=True)
    assert "/static/js/topology.js" in network
    assert "/static/js/network.js" in network


def test_page_response_keeps_security_headers_and_csp_for_scripts(client):
    response = client.get("/")
    headers = response.headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Referrer-Policy"] == "no-referrer"
    csp = headers["Content-Security-Policy"]
    assert "script-src 'self'" in csp
    script_policy = csp.split("script-src", 1)[1].split(";", 1)[0]
    assert "unsafe-inline" not in script_policy
    assert "unsafe-eval" not in script_policy
    assert "style-src 'self' 'unsafe-inline'" in csp


def test_frontend_pages_do_not_require_csrf_for_get(client):
    for path in NAV_LINKS + ("/",):
        response = client.get(path)
        assert response.status_code == 200
        assert "csrf" not in response.headers

"""Halaman antarmuka web WiFi Guardian.

Halaman dirender sebagai kerangka HTML; seluruh data operasional diambil oleh
JavaScript dari API JSON lokal pada origin yang sama. Tidak ada pemindaian
jaringan atau operasi sistem yang dijalankan oleh route halaman.
"""

from __future__ import annotations

from flask import Blueprint, render_template

from .. import __version__
from ..core.config import APP_NAME, APP_TAGLINE
from ..core.modes import describe_modes

bp = Blueprint("web", __name__)


@bp.app_context_processor
def inject_layout_context() -> dict[str, object]:
    return {
        "app_name": APP_NAME,
        "app_tagline": APP_TAGLINE,
        "app_version": __version__,
        "modes_meta": describe_modes(),
    }


def _page(
    template_name: str,
    *,
    active_page: str,
    page_title: str,
    page_subtitle: str,
) -> str:
    return render_template(
        template_name,
        active_page=active_page,
        page_title=page_title,
        page_subtitle=page_subtitle,
    )


@bp.get("/")
@bp.get("/dashboard")
def dashboard():
    return _page(
        "dashboard.html",
        active_page="dashboard",
        page_title="Dashboard",
        page_subtitle="Ringkasan keamanan jaringan lokal",
    )


@bp.get("/devices")
def devices():
    return _page(
        "devices.html",
        active_page="devices",
        page_title="Perangkat",
        page_subtitle="Inventaris perangkat jaringan rumah",
    )


@bp.get("/network")
def network():
    return _page(
        "network.html",
        active_page="network",
        page_title="Topologi & Cakupan",
        page_subtitle="Peta topologi dan otorisasi subnet",
    )


@bp.get("/events")
def events():
    return _page(
        "events.html",
        active_page="events",
        page_title="Peristiwa Keamanan",
        page_subtitle="Riwayat aktivitas dan peringatan lokal",
    )


@bp.get("/learning")
def learning():
    return _page(
        "learning.html",
        active_page="learning",
        page_title="Pembelajaran & Kuis",
        page_subtitle="Progres materi dan hasil kuis",
    )


@bp.get("/reports")
def reports():
    return _page(
        "reports.html",
        active_page="reports",
        page_title="Laporan",
        page_subtitle="Metadata laporan keamanan tersimpan",
    )


@bp.get("/labs")
def labs():
    return _page(
        "labs.html",
        active_page="labs",
        page_title="Laboratorium Serangan",
        page_subtitle="Simulasi edukatif aman (data sintetis)",
    )


@bp.get("/crypto")
def crypto():
    return _page(
        "crypto.html",
        active_page="crypto",
        page_title="Crypto Lab & PCAP",
        page_subtitle="Enkripsi, hashing, tanda tangan digital, dan analisis PCAP offline",
    )


@bp.get("/settings")
def settings():
    return _page(
        "settings.html",
        active_page="settings",
        page_title="Pengaturan",
        page_subtitle="Mode keselamatan dan keamanan aplikasi",
    )

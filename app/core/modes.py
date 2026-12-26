"""Model mode keselamatan dan penjaga izin WiFi Guardian.

Tiga mode yang didukung:
- Mode A (EDUCATION): penjelasan dan demonstrasi fiktif tanpa akses jaringan.
- Mode B (HOME_DEFENSE): inspeksi pasif dan pemantauan jaringan rumah yang
  diotorisasi.
- Mode C (ISOLATED_SIMULATION): simulasi serangan dan laboratorium dengan
  data sintetis.

Modul ini hanya mengambil keputusan kebijakan. Modul ini tidak menjalankan
perintah sistem, tidak membuka soket, dan tidak mengubah data apa pun.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from ipaddress import IPv4Network

from .validators import (
    MAX_ACTIVE_DISCOVERY_HOSTS,
    SafetyError,
    validate_authorized_subnet,
)


@dataclass(frozen=True, slots=True)
class ModeInfo:
    """Metadata yang ditampilkan di antarmuka untuk setiap mode."""

    code: str
    title: str
    summary: str
    network_access: str
    requires_confirmation: bool
    confirmation_phrase: str


class Mode(str, Enum):
    """Mode keselamatan aplikasi."""

    EDUCATION = "A"
    HOME_DEFENSE = "B"
    ISOLATED_SIMULATION = "C"

    @property
    def info(self) -> ModeInfo:
        return _MODE_INFO[self]

    @property
    def title(self) -> str:
        return self.info.title

    @property
    def summary(self) -> str:
        return self.info.summary

    @classmethod
    def from_code(cls, value: str | "Mode") -> "Mode":
        """Menerima 'A', 'B', 'C', 'MODE B', atau objek Mode."""

        if isinstance(value, cls):
            return value

        code = str(value or "").strip().upper()
        if code.startswith("MODE "):
            code = code[5:].strip()

        try:
            return cls(code)
        except ValueError as exc:
            raise SafetyError(
                "Mode tidak dikenal. Gunakan Mode A, B, atau C."
            ) from exc


_MODE_INFO: dict[Mode, ModeInfo] = {
    Mode.EDUCATION: ModeInfo(
        code="A",
        title="Mode A — Edukasi",
        summary=(
            "Penjelasan, diagram, kuis, dan demonstrasi fiktif tanpa akses "
            "ke jaringan nyata."
        ),
        network_access="Tidak ada akses jaringan",
        requires_confirmation=False,
        confirmation_phrase="",
    ),
    Mode.HOME_DEFENSE: ModeInfo(
        code="B",
        title="Mode B — Pertahanan Jaringan Rumah",
        summary=(
            "Inspeksi pasif dan pemantauan terotorisasi pada jaringan rumah "
            "pengguna sendiri."
        ),
        network_access="Hanya data jaringan lokal yang diotorisasi",
        requires_confirmation=True,
        confirmation_phrase="SAYA MENGERTI",
    ),
    Mode.ISOLATED_SIMULATION: ModeInfo(
        code="C",
        title="Mode C — Simulasi Terisolasi",
        summary=(
            "Simulasi Evil Twin, MITM, portal palsu, dan kriptografi dengan "
            "data sintetis di lingkungan lokal."
        ),
        network_access="Tidak ada akses jaringan nyata; hanya data sintetis",
        requires_confirmation=True,
        confirmation_phrase="SIMULASI TERISOLASI",
    ),
}


def parse_mode(value: str | Mode) -> Mode:
    """Alias eksplisit untuk mengubah kode mode menjadi enum Mode."""

    return Mode.from_code(value)


def describe_modes() -> list[dict[str, object]]:
    """Mengembalikan metadata semua mode untuk dipakai antarmuka/API."""

    return [
        {
            "code": mode.value,
            "title": mode.title,
            "summary": mode.summary,
            "network_access": mode.info.network_access,
            "requires_confirmation": mode.info.requires_confirmation,
            "confirmation_phrase": mode.info.confirmation_phrase,
        }
        for mode in Mode
    ]


@dataclass(frozen=True, slots=True)
class PermissionDecision:
    """Hasil keputusan izin beserta alasan yang dapat ditampilkan."""

    allowed: bool
    reason: str

    def __bool__(self) -> bool:
        return self.allowed


class SafetyGuard:
    """Kebijakan izin terpusat untuk seluruh modul aplikasi.

    Semua metode bersifat murni: tidak ada efek samping dan tidak ada akses
    jaringan. Route dan service wajib memeriksa keputusan ini sebelum
    menjalankan fitur yang relevan.
    """

    @staticmethod
    def can_access_learning(mode: Mode) -> PermissionDecision:
        return PermissionDecision(True, "Materi edukasi tersedia di semua mode.")

    @staticmethod
    def can_inspect_network(mode: Mode) -> PermissionDecision:
        if mode is Mode.HOME_DEFENSE:
            return PermissionDecision(
                True,
                "Inspeksi jaringan diizinkan secara pasif pada Mode B.",
            )
        return PermissionDecision(
            False,
            "Inspeksi jaringan nyata hanya tersedia pada Mode B "
            "(Pertahanan Jaringan Rumah).",
        )

    @staticmethod
    def can_run_monitoring(mode: Mode) -> PermissionDecision:
        if mode is Mode.HOME_DEFENSE:
            return PermissionDecision(
                True,
                "Pemantauan perangkat dan konfigurasi lokal diizinkan pada Mode B.",
            )
        return PermissionDecision(
            False,
            "Pemantauan jaringan hanya tersedia pada Mode B.",
        )

    @staticmethod
    def can_open_isolated_lab(mode: Mode) -> PermissionDecision:
        if mode is Mode.ISOLATED_SIMULATION:
            return PermissionDecision(
                True,
                "Laboratorium simulasi terisolasi diizinkan pada Mode C.",
            )
        return PermissionDecision(
            False,
            "Laboratorium simulasi interaktif hanya tersedia pada Mode C "
            "(Simulasi Terisolasi).",
        )

    @staticmethod
    def can_run_active_discovery(
        mode: Mode,
        authorized_subnet: str | IPv4Network | None,
        *,
        user_confirmed: bool,
        interface_subnet: str | IPv4Network | None = None,
        max_hosts: int = MAX_ACTIVE_DISCOVERY_HOSTS,
    ) -> PermissionDecision:
        """Memeriksa izin pemindaian host aktif (misalnya ping sweep lokal).

        Pemindaian hanya diizinkan jika seluruh syarat terpenuhi: Mode B,
        konfirmasi eksplisit pengguna, subnet rumah privat yang valid dan
        tidak terlalu luas, serta berada di dalam subnet antarmuka lokal.
        """

        if mode is not Mode.HOME_DEFENSE:
            return PermissionDecision(
                False,
                "Pemindaian host aktif hanya diizinkan pada Mode B.",
            )

        if not user_confirmed:
            return PermissionDecision(
                False,
                "Pemindaian host aktif memerlukan konfirmasi eksplisit pengguna.",
            )

        if authorized_subnet is None or not str(authorized_subnet).strip():
            return PermissionDecision(
                False,
                "Subnet rumah yang diotorisasi wajib ditentukan terlebih dahulu.",
            )

        try:
            network = validate_authorized_subnet(
                authorized_subnet,
                interface_subnet=interface_subnet,
                max_hosts=max_hosts,
            )
        except SafetyError as exc:
            return PermissionDecision(False, str(exc))

        return PermissionDecision(
            True,
            "Pemindaian host aktif diizinkan hanya pada subnet terotorisasi "
            f"{network}.",
        )

    @staticmethod
    def can_perform_privileged_operation(
        mode: Mode,
        *,
        user_confirmed: bool,
    ) -> PermissionDecision:
        """WiFi Guardian tidak pernah menjalankan operasi sistem berhak istimewa.

        Parameter ``user_confirmed`` tetap diterima agar pemanggil tidak
        menganggap konfirmasi saja sudah cukup untuk mendapat izin.
        """

        del mode, user_confirmed
        return PermissionDecision(
            False,
            "WiFi Guardian tidak menjalankan operasi sistem berhak istimewa "
            "secara otomatis. Pengguna harus menjalankan perintah manual di "
            "luar aplikasi.",
        )

    @staticmethod
    def can_access_router_admin(mode: Mode) -> PermissionDecision:
        """Aplikasi tidak pernah login atau mengubah konfigurasi router."""

        del mode
        return PermissionDecision(
            False,
            "WiFi Guardian tidak pernah login ke panel admin router atau "
            "mengubah konfigurasi router.",
        )

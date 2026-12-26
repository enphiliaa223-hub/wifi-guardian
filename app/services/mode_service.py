"""Layanan mode keselamatan, otorisasi subnet, dan integrasi SafetyGuard."""

from __future__ import annotations

import hmac
from typing import Any

from ..core.errors import ForbiddenError, ValidationError
from ..core.modes import Mode, SafetyGuard, parse_mode
from ..core.time_utils import utc_now
from ..core.validators import SafetyError, validate_authorized_subnet
from ..db import transaction
from . import settings_service
from .event_service import insert_event

_SCOPE_KEYS = (
    "authorized_home_subnet",
    "authorized_at",
    "discovery_confirmed_at",
)


def get_current_mode() -> Mode:
    """Membaca mode aktif dari database."""

    return parse_mode(settings_service.read_settings()["current_mode"])


def get_mode_state() -> dict[str, Any]:
    """Mengembalikan mode aktif beserta izin yang dihitung SafetyGuard."""

    values = settings_service.read_settings()
    mode = parse_mode(values["current_mode"])
    return {
        "mode": mode.value,
        "title": mode.title,
        "summary": mode.summary,
        "network_access": mode.info.network_access,
        "requires_confirmation": mode.info.requires_confirmation,
        "confirmation_phrase": mode.info.confirmation_phrase,
        "confirmed_at": values["mode_confirmed_at"] or None,
        "permissions": {
            "can_inspect_network": SafetyGuard.can_inspect_network(mode).allowed,
            "can_run_monitoring": SafetyGuard.can_run_monitoring(mode).allowed,
            "can_open_isolated_lab": SafetyGuard.can_open_isolated_lab(mode).allowed,
        },
    }


def get_scope_state() -> dict[str, Any]:
    """Mengembalikan status otorisasi subnet tanpa melakukan pemindaian."""

    values = settings_service.read_settings()
    subnet = values["authorized_home_subnet"]
    mode = parse_mode(values["current_mode"])
    return {
        "subnet": subnet,
        "authorized_at": values["authorized_at"] or None,
        "active": bool(subnet) and mode is Mode.HOME_DEFENSE,
    }


def switch_mode(target: Mode | str, confirmation: str | None = None) -> dict[str, Any]:
    """Mengganti mode dengan konfirmasi ketat dan pembersihan konteks aman."""

    mode = parse_mode(target)

    if mode.info.requires_confirmation:
        expected = mode.info.confirmation_phrase
        provided = confirmation.strip() if isinstance(confirmation, str) else ""
        if not hmac.compare_digest(provided, expected):
            raise ForbiddenError(
                "Konfirmasi tidak sesuai. Ketik "
                f"'{expected}' untuk beralih ke {mode.title}.",
                code="mode_confirmation_required",
                fields={"confirmation": f"Harus persis: {expected}"},
            )

    now = utc_now()

    with transaction() as connection:
        values = settings_service.read_settings(connection)
        previous = parse_mode(values["current_mode"])
        changed = previous is not mode

        has_scope_context = (
            any(bool(values[key]) for key in _SCOPE_KEYS)
            or values["monitoring_enabled"] == "1"
        )
        context_reset = False

        settings_service.write_setting(connection, "current_mode", mode.value, now=now)
        settings_service.write_setting(
            connection,
            "mode_confirmed_at",
            "" if mode is Mode.EDUCATION else now,
            now=now,
        )

        if mode is not Mode.HOME_DEFENSE:
            # Mode A dan C tidak boleh membawa otorisasi subnet atau status
            # pemantauan dari Mode B.
            context_reset = has_scope_context
            for key in _SCOPE_KEYS:
                settings_service.write_setting(connection, key, "", now=now)
            settings_service.write_setting(connection, "monitoring_enabled", "0", now=now)
            connection.execute("DELETE FROM network_snapshots")
        elif previous is not Mode.HOME_DEFENSE:
            # Memasuki Mode B selalu dimulai dari konteks otorisasi yang bersih.
            context_reset = has_scope_context
            for key in _SCOPE_KEYS:
                settings_service.write_setting(connection, key, "", now=now)
            settings_service.write_setting(connection, "monitoring_enabled", "0", now=now)
            connection.execute("DELETE FROM network_snapshots")

        if changed:
            insert_event(
                connection,
                event_type="mode_changed",
                severity="info",
                title="Mode keselamatan diubah",
                message=(
                    f"Mode {previous.value} ({previous.title}) diganti menjadi "
                    f"Mode {mode.value} ({mode.title})."
                ),
                source="api",
                metadata={
                    "from": previous.value,
                    "to": mode.value,
                    "context_reset": context_reset,
                    "confirmation_verified": mode.info.requires_confirmation,
                },
                created_at=now,
            )

    return get_mode_state()


def authorize_network_scope(subnet: str, confirmed: bool) -> dict[str, Any]:
    """Menyimpan subnet rumah terotorisasi tanpa menjalankan pemindaian.

    Operasi ini hanya mencatat cakupan yang diizinkan. Pemindaian host aktif
    tetap tidak dilakukan pada Tahap 3 dan nanti wajib melewati SafetyGuard
    serta validasi subnet antarmuka lokal.
    """

    mode = get_current_mode()
    decision = SafetyGuard.can_run_active_discovery(
        mode, subnet, user_confirmed=confirmed
    )
    if not decision.allowed:
        if mode is not Mode.HOME_DEFENSE:
            raise ForbiddenError(decision.reason, code="mode_forbidden")
        if not confirmed:
            raise ForbiddenError(decision.reason, code="confirmation_required")
        raise ValidationError(decision.reason, field="subnet")

    try:
        network = validate_authorized_subnet(subnet)
    except SafetyError as exc:
        raise ValidationError(str(exc), field="subnet") from exc

    now = utc_now()
    with transaction() as connection:
        settings_service.write_setting(
            connection, "authorized_home_subnet", str(network), now=now
        )
        settings_service.write_setting(connection, "authorized_at", now, now=now)
        settings_service.write_setting(connection, "discovery_confirmed_at", "", now=now)
        insert_event(
            connection,
            event_type="network_scope_authorized",
            severity="info",
            title="Subnet rumah diotorisasi",
            message=(
                f"Subnet {network} disimpan sebagai cakupan pemindaian aktif. "
                "Tidak ada pemindaian yang dijalankan."
            ),
            source="api",
            metadata={"subnet": str(network)},
            created_at=now,
        )

    return get_scope_state()


def revoke_network_scope() -> dict[str, Any]:
    """Mencabut otorisasi subnet dan menghentikan penandaan pemantauan."""

    now = utc_now()
    with transaction() as connection:
        values = settings_service.read_settings(connection)
        had_scope = bool(values["authorized_home_subnet"])
        for key in _SCOPE_KEYS:
            settings_service.write_setting(connection, key, "", now=now)
        settings_service.write_setting(connection, "monitoring_enabled", "0", now=now)

        if had_scope:
            insert_event(
                connection,
                event_type="network_scope_revoked",
                severity="info",
                title="Otorisasi subnet dicabut",
                message=(
                    "Otorisasi subnet rumah telah dicabut. Pemindaian aktif "
                    "tidak diizinkan sampai otorisasi baru diberikan."
                ),
                source="api",
                metadata={"previous_subnet": values["authorized_home_subnet"]},
                created_at=now,
            )

    return get_scope_state()

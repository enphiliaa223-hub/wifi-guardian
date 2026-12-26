"""Endpoint inventaris perangkat (hanya Mode B)."""

from __future__ import annotations

from flask import Blueprint, jsonify

from ..core.constants import DEVICE_SOURCES, DEVICE_STATUSES, DEVICE_TYPES
from ..core.errors import ForbiddenError, ValidationError
from ..core.input_validation import (
    MISSING,
    ensure_allowed_fields,
    ensure_json_object,
    normalize_ip_address,
    normalize_mac_address,
    optional_bool,
    optional_str,
    parse_query_choice,
    parse_query_int,
    require_bool,
    require_choice,
)
from ..core.modes import SafetyGuard
from ..services import device_service, mode_service
from ..services.device_service import DEVICE_EDITABLE_FIELDS

bp = Blueprint("api_devices", __name__, url_prefix="/api/devices")

_CREATE_FIELDS = frozenset(
    {
        "mac",
        "ip",
        "hostname",
        "vendor",
        "label",
        "device_type",
        "source",
        "status",
        "is_gateway",
        "is_self",
        "is_authorized",
        "notes",
    }
)
_TEXT_FIELD_LIMITS: dict[str, tuple[int, bool]] = {
    "hostname": (253, False),
    "vendor": (100, False),
    "label": (80, False),
    "notes": (500, True),
}
_BOOL_FIELDS = ("is_gateway", "is_self", "is_authorized")


@bp.before_request
def require_home_defense_mode():
    decision = SafetyGuard.can_inspect_network(mode_service.get_current_mode())
    if not decision.allowed:
        raise ForbiddenError(decision.reason, code="mode_forbidden")
    return None


def _parse_create_payload() -> dict:
    payload = ensure_json_object()
    ensure_allowed_fields(payload, _CREATE_FIELDS)

    raw_mac = optional_str(payload, "mac", default=None, max_length=64)
    mac = normalize_mac_address(raw_mac, "mac") if raw_mac is not None else None

    raw_ip = optional_str(payload, "ip", default=None, max_length=64)
    ip = normalize_ip_address(raw_ip, "ip") if raw_ip is not None else None

    if mac is None and ip is None:
        raise ValidationError(
            "Minimal satu dari 'mac' atau 'ip' wajib diisi.", field="mac"
        )

    parsed: dict = {
        "mac": mac,
        "ip": ip,
        "device_type": require_choice(
            payload, "device_type", DEVICE_TYPES, default="unknown"
        ),
        "source": require_choice(payload, "source", DEVICE_SOURCES, default="manual"),
        "status": require_choice(payload, "status", DEVICE_STATUSES, default="online"),
        "is_gateway": optional_bool(payload, "is_gateway", default=False),
        "is_self": optional_bool(payload, "is_self", default=False),
        "is_authorized": optional_bool(payload, "is_authorized", default=True),
    }

    for field, (max_length, multiline) in _TEXT_FIELD_LIMITS.items():
        parsed[field] = optional_str(
            payload,
            field,
            default=None,
            max_length=max_length,
            multiline=multiline,
        )

    return parsed


def _parse_patch_payload() -> dict:
    payload = ensure_json_object()
    ensure_allowed_fields(payload, DEVICE_EDITABLE_FIELDS)
    if not payload:
        raise ValidationError("Minimal satu field harus diisi.", field="_body")

    changes: dict = {}

    for field, (max_length, multiline) in _TEXT_FIELD_LIMITS.items():
        value = optional_str(
            payload,
            field,
            default=MISSING,
            max_length=max_length,
            multiline=multiline,
        )
        if value is not MISSING:
            changes[field] = value

    if "device_type" in payload:
        changes["device_type"] = require_choice(payload, "device_type", DEVICE_TYPES)
    if "status" in payload:
        changes["status"] = require_choice(payload, "status", DEVICE_STATUSES)
    for field in _BOOL_FIELDS:
        if field in payload:
            changes[field] = require_bool(payload, field)

    return changes


@bp.get("")
def list_devices():
    status = parse_query_choice("status", DEVICE_STATUSES)
    device_type = parse_query_choice("device_type", DEVICE_TYPES)
    limit = parse_query_int("limit", 100, min_value=1, max_value=500)
    offset = parse_query_int("offset", 0, min_value=0, max_value=1_000_000)

    devices, total = device_service.list_devices(
        status=status,
        device_type=device_type,
        limit=limit,
        offset=offset,
    )
    return jsonify(
        {
            "data": devices,
            "meta": {
                "count": len(devices),
                "total": total,
                "limit": limit,
                "offset": offset,
            },
        }
    )


@bp.post("")
def create_device():
    payload = _parse_create_payload()
    device = device_service.create_device(**payload)
    return jsonify({"data": device}), 201


@bp.get("/<int:device_id>")
def get_device(device_id: int):
    return jsonify({"data": device_service.get_device(device_id)})


@bp.patch("/<int:device_id>")
def update_device(device_id: int):
    changes = _parse_patch_payload()
    device = device_service.update_device(device_id, changes)
    return jsonify({"data": device})


@bp.delete("/<int:device_id>")
def delete_device(device_id: int):
    removed = device_service.delete_device(device_id)
    return jsonify(
        {
            "data": {
                "id": device_id,
                "deleted": True,
                "device": removed,
            }
        }
    )

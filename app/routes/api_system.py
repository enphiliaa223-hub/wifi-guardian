"""Endpoint sistem: health, sesi/CSRF, mode keselamatan, dan cakupan subnet."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify

from .. import __version__
from ..core.config import APP_NAME
from ..core.errors import ValidationError
from ..core.input_validation import (
    ensure_allowed_fields,
    ensure_json_object,
    optional_str,
    require_bool,
    require_str,
)
from ..core.modes import describe_modes, parse_mode
from ..core.security import get_csrf_token
from ..core.validators import SafetyError, validate_authorized_subnet
from ..db import get_db
from ..services import mode_service, settings_service

bp = Blueprint("api_system", __name__, url_prefix="/api")


@bp.get("/health")
def health():
    get_db().execute("SELECT 1").fetchone()
    values = settings_service.read_settings()
    return jsonify(
        {
            "data": {
                "status": "ok",
                "app": APP_NAME,
                "version": __version__,
                "database": "ok",
                "mode": parse_mode(values["current_mode"]).value,
            }
        }
    )


@bp.get("/session")
def session_info():
    token = get_csrf_token()
    return jsonify(
        {
            "data": {
                "csrf_token": token,
                "cookie_name": current_app.config["SESSION_COOKIE_NAME"],
                "mode": mode_service.get_current_mode().value,
            }
        }
    )


@bp.get("/modes")
def list_modes():
    state = mode_service.get_mode_state()
    return jsonify(
        {
            "data": describe_modes(),
            "meta": {"current_mode": state["mode"]},
        }
    )


@bp.get("/mode")
def get_mode():
    return jsonify({"data": mode_service.get_mode_state()})


@bp.post("/mode")
def set_mode():
    payload = ensure_json_object()
    ensure_allowed_fields(payload, {"mode", "confirmation"})

    raw_mode = require_str(payload, "mode", max_length=16)
    try:
        mode = parse_mode(raw_mode)
    except SafetyError as exc:
        raise ValidationError(str(exc), field="mode") from exc

    confirmation = optional_str(
        payload,
        "confirmation",
        default=None,
        max_length=64,
        blank_as_none=True,
    )
    state = mode_service.switch_mode(mode, confirmation)
    return jsonify({"data": state})


@bp.get("/settings")
def get_settings():
    return jsonify({"data": settings_service.get_public_settings()})


@bp.get("/network/scope")
def get_network_scope():
    return jsonify({"data": mode_service.get_scope_state()})


@bp.put("/network/scope")
def put_network_scope():
    payload = ensure_json_object()
    ensure_allowed_fields(payload, {"subnet", "confirm"})

    raw_subnet = require_str(payload, "subnet", max_length=43)
    try:
        network = validate_authorized_subnet(raw_subnet)
    except SafetyError as exc:
        raise ValidationError(str(exc), field="subnet") from exc

    confirmed = require_bool(payload, "confirm")
    scope = mode_service.authorize_network_scope(str(network), confirmed)
    return jsonify({"data": scope})


@bp.delete("/network/scope")
def delete_network_scope():
    scope = mode_service.revoke_network_scope()
    return jsonify({"data": scope})

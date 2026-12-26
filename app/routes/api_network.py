"""Endpoint inspeksi jaringan pasif dan monitoring Mode B."""

from __future__ import annotations

from flask import Blueprint, jsonify

from ..core.errors import ForbiddenError
from ..core.modes import SafetyGuard
from ..services import mode_service, network_inspector

bp = Blueprint("api_network", __name__, url_prefix="/api/network")


def _require_mode_b_inspection() -> None:
    decision = SafetyGuard.can_inspect_network(mode_service.get_current_mode())
    if not decision.allowed:
        raise ForbiddenError(decision.reason, code="mode_forbidden")


def _require_mode_b_monitoring() -> None:
    _require_mode_b_inspection()
    decision = SafetyGuard.can_run_monitoring(mode_service.get_current_mode())
    if not decision.allowed:
        raise ForbiddenError(decision.reason, code="mode_forbidden")


@bp.get("/inspection")
def get_inspection():
    _require_mode_b_inspection()
    return jsonify({"data": network_inspector.get_network_inspection()})


@bp.get("/monitor/status")
def monitor_status():
    _require_mode_b_inspection()
    return jsonify({"data": network_inspector.get_monitor_status()})


@bp.post("/monitor/refresh")
def monitor_refresh():
    _require_mode_b_monitoring()
    result = network_inspector.run_monitor_pass()
    return jsonify({"data": result})

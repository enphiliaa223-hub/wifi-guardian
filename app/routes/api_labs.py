"""Endpoint Attack Awareness Lab (data sintetis, tanpa operasi jaringan nyata)."""

from __future__ import annotations

from flask import Blueprint, jsonify

from ..core.errors import ForbiddenError
from ..core.input_validation import ensure_allowed_fields, ensure_json_object
from ..core.modes import SafetyGuard
from ..services import lab_service, mode_service

bp = Blueprint("api_labs", __name__, url_prefix="/api/labs")


@bp.before_request
def require_mode_c():
    decision = SafetyGuard.can_open_isolated_lab(mode_service.get_current_mode())
    if not decision.allowed:
        raise ForbiddenError(decision.reason, code="mode_forbidden")
    return None


@bp.get("/evil-twin")
def evil_twin():
    return jsonify({"data": lab_service.get_evil_twin_scenario()})


@bp.get("/mitm")
def mitm():
    return jsonify({"data": lab_service.get_mitm_scenario()})


@bp.get("/fake-login")
def fake_login():
    return jsonify({"data": lab_service.get_fake_login_scenario()})


@bp.get("/public-wifi")
def public_wifi():
    return jsonify({"data": lab_service.get_public_wifi_scenario()})


@bp.get("/quiz")
def quiz():
    return jsonify({"data": lab_service.get_quiz_public()})


@bp.post("/quiz/grade")
def quiz_grade():
    payload = ensure_json_object()
    ensure_allowed_fields(payload, {"answers"})
    answers = payload.get("answers")
    if not isinstance(answers, dict):
        from ..core.errors import ValidationError
        raise ValidationError("Field 'answers' harus berupa objek.", field="answers")
    result = lab_service.grade_quiz(answers)
    return jsonify({"data": result})

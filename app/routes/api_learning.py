"""Endpoint progres belajar dan hasil kuis."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..core.constants import (
    LEARNING_STATUSES,
    MAX_QUIZ_TOTAL,
    QUIZ_PASS_SCORE,
)
from ..core.errors import ForbiddenError, ValidationError
from ..core.input_validation import (
    ensure_allowed_fields,
    ensure_json_object,
    optional_str,
    parse_query_choice,
    parse_query_int,
    require_choice,
    require_int,
    require_str,
    validate_slug,
)
from ..core.modes import SafetyGuard
from ..services import learning_service, mode_service

bp = Blueprint("api_learning", __name__, url_prefix="/api/learning")


@bp.before_request
def require_learning_access():
    decision = SafetyGuard.can_access_learning(mode_service.get_current_mode())
    if not decision.allowed:
        raise ForbiddenError(decision.reason, code="mode_forbidden")
    return None


def _optional_level() -> int | None:
    if request.args.get("level") is None:
        return None
    return parse_query_int("level", 1, min_value=1, max_value=5)


@bp.get("/progress")
def list_progress():
    level = _optional_level()
    status = parse_query_choice("status", LEARNING_STATUSES)
    limit = parse_query_int("limit", 100, min_value=1, max_value=500)
    offset = parse_query_int("offset", 0, min_value=0, max_value=1_000_000)

    items, total = learning_service.list_progress(
        level=level,
        status=status,
        limit=limit,
        offset=offset,
    )
    return jsonify(
        {
            "data": items,
            "meta": {
                "count": len(items),
                "total": total,
                "limit": limit,
                "offset": offset,
            },
        }
    )


@bp.put("/progress/<lesson_key>")
def put_progress(lesson_key: str):
    validate_slug(lesson_key, "lesson_key")
    payload = ensure_json_object()
    ensure_allowed_fields(payload, {"level", "status"})

    level = require_int(payload, "level", min_value=1, max_value=5)
    status = require_choice(payload, "status", LEARNING_STATUSES)

    progress = learning_service.upsert_progress(
        lesson_key, level=level, status=status
    )
    return jsonify({"data": progress})


@bp.delete("/progress/<lesson_key>")
def delete_progress(lesson_key: str):
    validate_slug(lesson_key, "lesson_key")
    learning_service.delete_progress(lesson_key)
    return jsonify({"data": {"lesson_key": lesson_key, "deleted": True}})


@bp.get("/path")
def learning_path():
    return jsonify({"data": learning_service.get_learning_path()})


@bp.get("/quiz-results")
def list_quiz_results():
    level = _optional_level()
    quiz_key = request.args.get("quiz_key")
    if quiz_key is not None:
        quiz_key = validate_slug(quiz_key, "quiz_key")

    limit = parse_query_int("limit", 50, min_value=1, max_value=200)
    offset = parse_query_int("offset", 0, min_value=0, max_value=1_000_000)

    items, total = learning_service.list_quiz_results(
        quiz_key=quiz_key,
        level=level,
        limit=limit,
        offset=offset,
    )
    return jsonify(
        {
            "data": items,
            "meta": {
                "count": len(items),
                "total": total,
                "limit": limit,
                "offset": offset,
                "pass_score": QUIZ_PASS_SCORE,
            },
        }
    )


@bp.post("/quiz-results")
def create_quiz_result():
    payload = ensure_json_object()
    ensure_allowed_fields(
        payload,
        {"quiz_key", "lesson_key", "level", "correct_count", "total_count"},
    )

    quiz_key = validate_slug(
        require_str(payload, "quiz_key", max_length=64), "quiz_key"
    )
    raw_lesson_key = optional_str(payload, "lesson_key", default=None, max_length=64)
    lesson_key = (
        validate_slug(raw_lesson_key, "lesson_key")
        if raw_lesson_key is not None
        else None
    )

    level = require_int(payload, "level", min_value=1, max_value=5)
    total_count = require_int(
        payload, "total_count", min_value=1, max_value=MAX_QUIZ_TOTAL
    )
    correct_count = require_int(
        payload, "correct_count", min_value=0, max_value=MAX_QUIZ_TOTAL
    )
    if correct_count > total_count:
        raise ValidationError(
            "Jumlah jawaban benar tidak boleh melebihi total soal.",
            field="correct_count",
        )

    result = learning_service.record_quiz_result(
        quiz_key=quiz_key,
        lesson_key=lesson_key,
        level=level,
        correct_count=correct_count,
        total_count=total_count,
    )
    return jsonify({"data": result}), 201

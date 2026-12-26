"""Endpoint metadata laporan keamanan (Tahap 8)."""

from __future__ import annotations

from flask import Blueprint, jsonify, send_file

from ..core.errors import ForbiddenError, ValidationError
from ..core.input_validation import ensure_allowed_fields, ensure_json_object, parse_query_int
from ..core.modes import SafetyGuard
from ..services import mode_service, report_service
from ..services import report_generator

bp = Blueprint("api_reports", __name__, url_prefix="/api/reports")


@bp.get("")
def list_reports():
    limit = parse_query_int("limit", 50, min_value=1, max_value=200)
    offset = parse_query_int("offset", 0, min_value=0, max_value=1_000_000)

    reports, total = report_service.list_reports(limit=limit, offset=offset)
    return jsonify(
        {
            "data": reports,
            "meta": {
                "count": len(reports),
                "total": total,
                "limit": limit,
                "offset": offset,
            },
        }
    )


@bp.get("/<int:report_id>")
def get_report(report_id: int):
    return jsonify({"data": report_service.get_report(report_id)})


@bp.post("/generate")
def generate_report():
    decision = SafetyGuard.can_inspect_network(mode_service.get_current_mode())
    if not decision.allowed:
        raise ForbiddenError(decision.reason, code="mode_forbidden")
    payload = ensure_json_object()
    ensure_allowed_fields(payload, {"format"})
    fmt = payload.get("format", "pdf")
    if not isinstance(fmt, str) or fmt not in {"pdf", "html"}:
        raise ValidationError("Format laporan harus 'pdf' atau 'html'.", field="format")
    result = report_generator.generate_audit_report(fmt)
    return jsonify({"data": result}), 201


@bp.get("/latest-audit")
def latest_audit():
    data = report_generator.get_latest_audit_summary()
    return jsonify({"data": data})


@bp.get("/<int:report_id>/download")
def download_report(report_id: int):
    path = report_generator.get_report_file_path(report_id)
    return send_file(path, as_attachment=True, download_name=path.name)


@bp.delete("/<int:report_id>")
def delete_report(report_id: int):
    decision = SafetyGuard.can_inspect_network(mode_service.get_current_mode())
    if not decision.allowed:
        raise ForbiddenError(decision.reason, code="mode_forbidden")

    removed = report_service.delete_report(report_id)
    return jsonify({"data": {"id": report_id, "deleted": True, "report": removed}})

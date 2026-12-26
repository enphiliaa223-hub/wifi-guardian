"""Endpoint riwayat peristiwa keamanan lokal."""

from __future__ import annotations

from flask import Blueprint, jsonify

from ..core.constants import EVENT_SEVERITIES, EVENT_TYPES
from ..core.input_validation import (
    parse_query_bool,
    parse_query_choice,
    parse_query_int,
)
from ..services import event_service

bp = Blueprint("api_events", __name__, url_prefix="/api/events")


@bp.get("")
def list_events():
    event_type = parse_query_choice("event_type", EVENT_TYPES)
    severity = parse_query_choice("severity", EVENT_SEVERITIES)
    acknowledged = parse_query_bool("acknowledged", default=None)
    limit = parse_query_int("limit", 50, min_value=1, max_value=200)
    offset = parse_query_int("offset", 0, min_value=0, max_value=1_000_000)

    events, total = event_service.list_events(
        event_type=event_type,
        severity=severity,
        acknowledged=acknowledged,
        limit=limit,
        offset=offset,
    )
    return jsonify(
        {
            "data": events,
            "meta": {
                "count": len(events),
                "total": total,
                "limit": limit,
                "offset": offset,
            },
        }
    )


@bp.get("/<int:event_id>")
def get_event(event_id: int):
    return jsonify({"data": event_service.get_event(event_id)})


@bp.post("/<int:event_id>/acknowledge")
def acknowledge_event(event_id: int):
    return jsonify({"data": event_service.acknowledge_event(event_id)})

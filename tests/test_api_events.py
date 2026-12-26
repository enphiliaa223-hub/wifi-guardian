"""Tes endpoint riwayat peristiwa keamanan lokal."""

from __future__ import annotations

import pytest

from app.services.event_service import record_event


@pytest.fixture
def seeded_events(app):
    with app.app_context():
        first = record_event(
            event_type="security_warning",
            severity="warning",
            title="Peringatan pertama",
            message="Peringatan keamanan pertama untuk pengujian.",
            source="test",
            metadata={"urutan": 1},
        )
        second = record_event(
            event_type="dns_changed",
            severity="info",
            title="Konfigurasi DNS berubah",
            message="Perubahan DNS terdeteksi untuk pengujian.",
            source="test",
            metadata={"urutan": 2},
        )
        third = record_event(
            event_type="security_warning",
            severity="critical",
            title="Peringatan kritis",
            message="Peringatan keamanan kritis untuk pengujian.",
            source="test",
            metadata={"urutan": 3},
        )
    return [first, second, third]


def test_events_list_newest_first_and_pagination(client, seeded_events):
    first, second, third = seeded_events

    response = client.get("/api/events")
    assert response.status_code == 200
    body = response.get_json()
    assert [item["id"] for item in body["data"]] == [
        third["id"],
        second["id"],
        first["id"],
    ]
    assert body["meta"] == {"count": 3, "total": 3, "limit": 50, "offset": 0}

    page = client.get("/api/events?limit=2&offset=1").get_json()
    assert [item["id"] for item in page["data"]] == [second["id"], first["id"]]
    assert page["meta"] == {"count": 2, "total": 3, "limit": 2, "offset": 1}


def test_event_detail_and_acknowledged_shape(client, seeded_events):
    second = seeded_events[1]
    response = client.get(f"/api/events/{second['id']}")
    assert response.status_code == 200
    event = response.get_json()["data"]
    assert event["id"] == second["id"]
    assert event["event_type"] == "dns_changed"
    assert event["severity"] == "info"
    assert event["metadata"] == {"urutan": 2}
    assert event["acknowledged"] is False
    assert event["acknowledged_at"] is None


def test_events_filter_by_type_severity_and_acknowledged(client, seeded_events):
    first, second, third = seeded_events

    warnings = client.get("/api/events?event_type=security_warning").get_json()
    assert [item["id"] for item in warnings["data"]] == [third["id"], first["id"]]
    assert warnings["meta"]["total"] == 2

    infos = client.get("/api/events?severity=info").get_json()
    assert [item["id"] for item in infos["data"]] == [second["id"]]

    unacknowledged = client.get("/api/events?acknowledged=false").get_json()
    assert unacknowledged["meta"]["total"] == 3

    acknowledged = client.get("/api/events?acknowledged=true").get_json()
    assert acknowledged["meta"]["total"] == 0
    assert acknowledged["data"] == []


@pytest.mark.parametrize(
    ("query", "field"),
    [
        ("event_type=tidak_dikenal", "event_type"),
        ("severity=fatal", "severity"),
        ("acknowledged=mungkin", "acknowledged"),
        ("limit=0", "limit"),
        ("limit=201", "limit"),
        ("offset=-1", "offset"),
        ("limit=abc", "limit"),
    ],
)
def test_events_reject_invalid_query_parameters(client, query, field):
    response = client.get(f"/api/events?{query}")
    assert response.status_code == 422
    error = response.get_json()["error"]
    assert error["code"] == "validation_error"
    assert field in error["fields"]


def test_acknowledge_event_is_idempotent_and_filterable(
    client, csrf_headers, seeded_events
):
    first, second, third = seeded_events

    response = client.post(
        f"/api/events/{first['id']}/acknowledge", headers=csrf_headers
    )
    assert response.status_code == 200
    acknowledged = response.get_json()["data"]
    assert acknowledged["acknowledged"] is True
    assert acknowledged["acknowledged_at"] is not None
    acknowledged_at = acknowledged["acknowledged_at"]

    repeated = client.post(
        f"/api/events/{first['id']}/acknowledge", headers=csrf_headers
    )
    assert repeated.status_code == 200
    assert repeated.get_json()["data"]["acknowledged_at"] == acknowledged_at

    only_acknowledged = client.get("/api/events?acknowledged=true").get_json()
    assert [item["id"] for item in only_acknowledged["data"]] == [first["id"]]

    only_open = client.get("/api/events?acknowledged=false").get_json()
    assert [item["id"] for item in only_open["data"]] == [
        third["id"],
        second["id"],
    ]


def test_missing_event_returns_not_found(client, csrf_headers):
    missing_detail = client.get("/api/events/999999")
    assert missing_detail.status_code == 404
    assert missing_detail.get_json()["error"]["code"] == "event_not_found"

    missing_ack = client.post(
        "/api/events/999999/acknowledge", headers=csrf_headers
    )
    assert missing_ack.status_code == 404
    assert missing_ack.get_json()["error"]["code"] == "event_not_found"


def test_events_cannot_be_created_arbitrarily_via_api(client, csrf_headers):
    response = client.post("/api/events", json={"event_type": "security_warning"}, headers=csrf_headers)
    assert response.status_code == 405
    assert response.get_json()["error"]["code"] == "method_not_allowed"

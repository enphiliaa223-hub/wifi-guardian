"""Tes endpoint metadata laporan keamanan."""

from __future__ import annotations

import pytest

from app.services import report_service


@pytest.fixture
def seeded_reports(app):
    with app.app_context():
        first = report_service.create_report(
            title="Laporan Jaringan Rumah",
            report_format="html",
            summary="Ringkasan keamanan jaringan rumah.",
            overall_score=82,
            file_name="laporan-rumah.html",
        )
        second = report_service.create_report(
            title="Laporan Edukasi",
            report_format="pdf",
            report_type="educational",
            summary="Ringkasan materi edukasi.",
            overall_score=90,
            file_name="laporan-edukasi.pdf",
        )
    return [first, second]


def test_list_reports_available_in_default_mode_with_metadata(
    client, seeded_reports
):
    first, second = seeded_reports
    response = client.get("/api/reports")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"

    body = response.get_json()
    assert [item["id"] for item in body["data"]] == [second["id"], first["id"]]
    assert body["meta"] == {"count": 2, "total": 2, "limit": 50, "offset": 0}
    assert body["data"][0]["report_format"] == "pdf"
    assert body["data"][0]["report_type"] == "educational"
    assert body["data"][1]["overall_score"] == 82


def test_report_detail_and_not_found(client, seeded_reports):
    first, _ = seeded_reports
    detail = client.get(f"/api/reports/{first['id']}")
    assert detail.status_code == 200
    data = detail.get_json()["data"]
    assert data["id"] == first["id"]
    assert data["title"] == "Laporan Jaringan Rumah"
    assert data["file_name"] == "laporan-rumah.html"
    assert data["status"] == "generated"
    assert data["generated_at"].endswith("Z")

    missing = client.get("/api/reports/999999")
    assert missing.status_code == 404
    assert missing.get_json()["error"]["code"] == "report_not_found"


def test_report_creation_records_security_event(app, client, seeded_reports):
    first, second = seeded_reports
    events = client.get("/api/events?event_type=report_generated").get_json()["data"]
    assert len(events) == 2
    assert {event["metadata"]["report_id"] for event in events} == {
        first["id"],
        second["id"],
    }
    assert all(event["related_device_id"] is None for event in events)


def test_delete_report_requires_mode_b(client, csrf_headers, seeded_reports):
    first, _ = seeded_reports
    denied = client.delete(f"/api/reports/{first['id']}", headers=csrf_headers)
    assert denied.status_code == 403
    assert denied.get_json()["error"]["code"] == "mode_forbidden"
    assert client.get(f"/api/reports/{first['id']}").status_code == 200


def test_delete_report_in_mode_b_and_missing_report(
    client, csrf_headers, mode_b, seeded_reports
):
    first, second = seeded_reports
    deleted = client.delete(f"/api/reports/{first['id']}", headers=csrf_headers)
    assert deleted.status_code == 200
    body = deleted.get_json()["data"]
    assert body["id"] == first["id"]
    assert body["deleted"] is True
    assert body["report"]["title"] == "Laporan Jaringan Rumah"

    assert client.get(f"/api/reports/{first['id']}").status_code == 404
    remaining = client.get("/api/reports").get_json()
    assert [item["id"] for item in remaining["data"]] == [second["id"]]
    assert remaining["meta"]["total"] == 1

    again = client.delete(f"/api/reports/{first['id']}", headers=csrf_headers)
    assert again.status_code == 404
    assert again.get_json()["error"]["code"] == "report_not_found"


@pytest.mark.parametrize(
    ("query", "field"),
    [
        ("limit=0", "limit"),
        ("limit=201", "limit"),
        ("limit=abc", "limit"),
        ("offset=-1", "offset"),
    ],
)
def test_reports_reject_invalid_query_parameters(client, query, field):
    response = client.get(f"/api/reports?{query}")
    assert response.status_code == 422
    assert field in response.get_json()["error"]["fields"]


def test_reports_pagination(client, seeded_reports):
    first, second = seeded_reports
    page = client.get("/api/reports?limit=1&offset=1").get_json()
    assert [item["id"] for item in page["data"]] == [first["id"]]
    assert page["meta"] == {"count": 1, "total": 2, "limit": 1, "offset": 1}

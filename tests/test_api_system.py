"""Tes endpoint sistem: health, sesi, mode A/B/C, pengaturan, dan subnet."""

from __future__ import annotations

import pytest

from app.core.config import APP_NAME
from app.db import transaction
from app.services import settings_service


def test_root_serves_dashboard_html(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.content_type.startswith("text/html")
    html = response.get_data(as_text=True)
    assert '<html lang="id">' in html
    assert "Dashboard Keamanan" in html
    assert APP_NAME in html
    assert "/static/js/dashboard.js" in html

    dashboard = client.get("/dashboard")
    assert dashboard.status_code == 200
    assert "Dashboard Keamanan" in dashboard.get_data(as_text=True)


def test_health_endpoint_reports_database_and_default_mode(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["status"] == "ok"
    assert data["database"] == "ok"
    assert data["mode"] == "A"
    assert data["app"] == APP_NAME
    assert "secret" not in str(data).lower()


def test_session_endpoint_creates_csrf_token_and_hardened_cookie(client):
    response = client.get("/api/session")
    assert response.status_code == 200
    data = response.get_json()["data"]
    token = data["csrf_token"]
    assert isinstance(token, str) and len(token) >= 32
    assert data["cookie_name"] == "wifi_guardian_session"
    assert data["mode"] == "A"

    cookie = response.headers.get("Set-Cookie", "")
    assert "wifi_guardian_session=" in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=Strict" in cookie
    assert "Path=/" in cookie

    second = client.get("/api/session").get_json()["data"]["csrf_token"]
    assert second == token


def test_modes_endpoint_returns_three_modes(client):
    response = client.get("/api/modes")
    assert response.status_code == 200
    body = response.get_json()
    assert [item["code"] for item in body["data"]] == ["A", "B", "C"]
    assert body["meta"]["current_mode"] == "A"


def test_default_mode_state_is_education_without_network_permissions(client):
    data = client.get("/api/mode").get_json()["data"]
    assert data["mode"] == "A"
    assert data["permissions"] == {
        "can_inspect_network": False,
        "can_run_monitoring": False,
        "can_open_isolated_lab": False,
    }
    assert data["confirmed_at"] is None


def test_default_settings_are_safe(client):
    data = client.get("/api/settings").get_json()["data"]
    assert data == {
        "current_mode": "A",
        "authorized_home_subnet": "",
        "authorized_at": None,
        "mode_confirmed_at": None,
        "discovery_confirmed_at": None,
        "monitoring_enabled": False,
    }


@pytest.mark.parametrize(
    "payload",
    [
        {"mode": "B"},
        {"mode": "B", "confirmation": "salah"},
        {"mode": "B", "confirmation": ""},
        {"mode": "C", "confirmation": "SAYA MENGERTI"},
    ],
)
def test_mode_b_and_c_require_exact_confirmation(client, csrf_headers, payload):
    response = client.post("/api/mode", json=payload, headers=csrf_headers)
    assert response.status_code == 403
    error = response.get_json()["error"]
    assert error["code"] == "mode_confirmation_required"
    assert "confirmation" in error["fields"]
    assert client.get("/api/mode").get_json()["data"]["mode"] == "A"


def test_switch_to_mode_b_grants_only_home_defense_permissions(client, csrf_headers):
    response = client.post(
        "/api/mode",
        json={"mode": "B", "confirmation": "  SAYA MENGERTI  "},
        headers=csrf_headers,
    )
    assert response.status_code == 200
    state = response.get_json()["data"]
    assert state["mode"] == "B"
    assert state["confirmed_at"] is not None
    assert state["permissions"] == {
        "can_inspect_network": True,
        "can_run_monitoring": True,
        "can_open_isolated_lab": False,
    }

    settings = client.get("/api/settings").get_json()["data"]
    assert settings["current_mode"] == "B"
    assert settings["authorized_home_subnet"] == ""
    assert settings["monitoring_enabled"] is False

    events = client.get("/api/events?event_type=mode_changed").get_json()["data"]
    assert len(events) == 1
    assert events[0]["metadata"]["from"] == "A"
    assert events[0]["metadata"]["to"] == "B"
    assert events[0]["acknowledged"] is False


def test_mode_b_to_c_clears_scope_and_monitoring_context(app, client, csrf_headers, mode_b):
    scope = client.put(
        "/api/network/scope",
        json={"subnet": "192.168.1.0/24", "confirm": True},
        headers=csrf_headers,
    )
    assert scope.status_code == 200
    assert scope.get_json()["data"]["active"] is True

    with app.app_context():
        with transaction() as connection:
            settings_service.write_setting(connection, "monitoring_enabled", "1")

    response = client.post(
        "/api/mode",
        json={"mode": "C", "confirmation": "SIMULASI TERISOLASI"},
        headers=csrf_headers,
    )
    assert response.status_code == 200
    state = response.get_json()["data"]
    assert state["mode"] == "C"
    assert state["permissions"] == {
        "can_inspect_network": False,
        "can_run_monitoring": False,
        "can_open_isolated_lab": True,
    }

    current_scope = client.get("/api/network/scope").get_json()["data"]
    assert current_scope == {"subnet": "", "authorized_at": None, "active": False}

    settings = client.get("/api/settings").get_json()["data"]
    assert settings["authorized_home_subnet"] == ""
    assert settings["authorized_at"] is None
    assert settings["discovery_confirmed_at"] is None
    assert settings["monitoring_enabled"] is False

    events = client.get("/api/events?event_type=mode_changed").get_json()["data"]
    assert events[0]["metadata"]["from"] == "B"
    assert events[0]["metadata"]["to"] == "C"
    assert events[0]["metadata"]["context_reset"] is True


def test_switch_back_to_mode_a_needs_no_confirmation(client, csrf_headers, mode_c):
    response = client.post("/api/mode", json={"mode": "A"}, headers=csrf_headers)
    assert response.status_code == 200
    state = response.get_json()["data"]
    assert state["mode"] == "A"
    assert state["confirmed_at"] is None
    assert state["permissions"]["can_inspect_network"] is False


def test_switch_to_same_mode_b_keeps_existing_scope(client, csrf_headers, mode_b):
    client.put(
        "/api/network/scope",
        json={"subnet": "192.168.1.0/24", "confirm": True},
        headers=csrf_headers,
    )
    response = client.post(
        "/api/mode",
        json={"mode": "B", "confirmation": "SAYA MENGERTI"},
        headers=csrf_headers,
    )
    assert response.status_code == 200
    assert client.get("/api/network/scope").get_json()["data"]["subnet"] == "192.168.1.0/24"
    assert len(client.get("/api/events?event_type=mode_changed").get_json()["data"]) == 1


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"mode": "D"}, "mode"),
        ({"mode": ""}, "mode"),
        ({"mode": 1}, "mode"),
        ({"mode": "A", "extra": "x"}, "extra"),
        ({}, "mode"),
    ],
)
def test_switch_mode_validates_input(client, csrf_headers, payload, field):
    response = client.post("/api/mode", json=payload, headers=csrf_headers)
    assert response.status_code == 422
    error = response.get_json()["error"]
    assert error["code"] == "validation_error"
    assert field in error["fields"]


def test_network_scope_requires_mode_b(client, csrf_headers):
    response = client.put(
        "/api/network/scope",
        json={"subnet": "192.168.1.0/24", "confirm": True},
        headers=csrf_headers,
    )
    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "mode_forbidden"
    assert client.get("/api/network/scope").get_json()["data"]["active"] is False


def test_network_scope_requires_explicit_confirmation(client, csrf_headers, mode_b):
    response = client.put(
        "/api/network/scope",
        json={"subnet": "192.168.1.0/24", "confirm": False},
        headers=csrf_headers,
    )
    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "confirmation_required"
    assert client.get("/api/network/scope").get_json()["data"]["active"] is False

    missing = client.put(
        "/api/network/scope",
        json={"subnet": "192.168.1.0/24"},
        headers=csrf_headers,
    )
    assert missing.status_code == 422
    assert "confirm" in missing.get_json()["error"]["fields"]

    wrong_type = client.put(
        "/api/network/scope",
        json={"subnet": "192.168.1.0/24", "confirm": "true"},
        headers=csrf_headers,
    )
    assert wrong_type.status_code == 422
    assert "confirm" in wrong_type.get_json()["error"]["fields"]


@pytest.mark.parametrize(
    "subnet",
    [
        "8.8.8.0/24",
        "192.168.1.10/24",
        "10.0.0.0/23",
        "172.32.0.0/24",
        "fd00:1234::/64",
        "bukan-subnet",
        "",
    ],
)
def test_network_scope_rejects_unsafe_or_invalid_subnets(
    client, csrf_headers, mode_b, subnet
):
    response = client.put(
        "/api/network/scope",
        json={"subnet": subnet, "confirm": True},
        headers=csrf_headers,
    )
    assert response.status_code == 422
    error = response.get_json()["error"]
    assert error["code"] == "validation_error"
    assert "subnet" in error["fields"]
    assert client.get("/api/network/scope").get_json()["data"]["active"] is False


@pytest.mark.parametrize(
    ("subnet", "canonical"),
    [
        ("10.0.2.0/24", "10.0.2.0/24"),
        ("172.16.5.0/24", "172.16.5.0/24"),
        ("192.168.1.0/25", "192.168.1.0/25"),
    ],
)
def test_network_scope_accepts_private_home_subnets(
    client, csrf_headers, mode_b, subnet, canonical
):
    response = client.put(
        "/api/network/scope",
        json={"subnet": subnet, "confirm": True},
        headers=csrf_headers,
    )
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["subnet"] == canonical
    assert data["active"] is True
    assert data["authorized_at"] is not None


def test_authorizing_network_scope_only_records_scope(client, csrf_headers, mode_b):
    response = client.put(
        "/api/network/scope",
        json={"subnet": "192.168.1.0/24", "confirm": True},
        headers=csrf_headers,
    )
    assert response.status_code == 200

    settings = client.get("/api/settings").get_json()["data"]
    assert settings["authorized_home_subnet"] == "192.168.1.0/24"
    assert settings["monitoring_enabled"] is False
    assert settings["discovery_confirmed_at"] is None

    events = client.get(
        "/api/events?event_type=network_scope_authorized"
    ).get_json()["data"]
    assert len(events) == 1
    assert events[0]["metadata"]["subnet"] == "192.168.1.0/24"
    assert "Tidak ada pemindaian" in events[0]["message"]


def test_revoke_network_scope_is_idempotent_and_events_logged_once(
    client, csrf_headers, mode_b
):
    client.put(
        "/api/network/scope",
        json={"subnet": "192.168.1.0/24", "confirm": True},
        headers=csrf_headers,
    )

    first = client.delete("/api/network/scope", headers=csrf_headers)
    assert first.status_code == 200
    assert first.get_json()["data"] == {
        "subnet": "",
        "authorized_at": None,
        "active": False,
    }

    second = client.delete("/api/network/scope", headers=csrf_headers)
    assert second.status_code == 200
    assert second.get_json()["data"]["active"] is False

    events = client.get(
        "/api/events?event_type=network_scope_revoked"
    ).get_json()["data"]
    assert len(events) == 1
    assert events[0]["metadata"]["previous_subnet"] == "192.168.1.0/24"
    settings = client.get("/api/settings").get_json()["data"]
    assert settings["authorized_home_subnet"] == ""
    assert settings["monitoring_enabled"] is False

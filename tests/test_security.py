"""Tes keamanan sesi, CSRF, host, header HTTP, dan penanganan error."""

from __future__ import annotations

import pytest

from app.services.event_service import record_event

STATE_CHANGING_ENDPOINTS = (
    ("post", "/api/mode"),
    ("put", "/api/network/scope"),
    ("delete", "/api/network/scope"),
    ("post", "/api/devices"),
    ("patch", "/api/devices/1"),
    ("delete", "/api/devices/1"),
    ("post", "/api/events/1/acknowledge"),
    ("put", "/api/learning/progress/lesson-01"),
    ("delete", "/api/learning/progress/lesson-01"),
    ("post", "/api/learning/quiz-results"),
    ("delete", "/api/reports/1"),
)


@pytest.mark.parametrize(("method", "path"), STATE_CHANGING_ENDPOINTS)
def test_state_changing_endpoints_reject_missing_csrf_token(client, method, path):
    response = client.open(path, method=method.upper(), json={})
    assert response.status_code == 400
    error = response.get_json()["error"]
    assert error["code"] == "csrf_failed"
    assert "csrf" in error["message"].lower()


def test_wrong_csrf_token_is_rejected(client, csrf_token):
    response = client.post(
        "/api/mode",
        json={"mode": "A"},
        headers={"X-CSRF-Token": "token-palsu"},
    )
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "csrf_failed"
    assert csrf_token != "token-palsu"


def test_csrf_token_in_query_or_json_is_not_accepted(client, csrf_token):
    in_query = client.post(
        f"/api/mode?csrf_token={csrf_token}",
        json={"mode": "A"},
    )
    assert in_query.status_code == 400
    assert in_query.get_json()["error"]["code"] == "csrf_failed"

    in_json = client.post(
        "/api/mode",
        json={"mode": "A", "csrf_token": csrf_token},
    )
    assert in_json.status_code == 400
    assert in_json.get_json()["error"]["code"] == "csrf_failed"


def test_csrf_header_alias_x_csrftoken_is_accepted(client, csrf_token):
    response = client.post(
        "/api/mode",
        json={"mode": "A"},
        headers={"X-CSRFToken": csrf_token},
    )
    assert response.status_code == 200


def test_csrf_form_field_is_accepted_for_non_json_action(app, client, csrf_token):
    with app.app_context():
        event = record_event(
            event_type="security_warning",
            severity="info",
            title="Uji form",
            message="Uji token CSRF dari field form.",
        )

    response = client.post(
        f"/api/events/{event['id']}/acknowledge",
        data={"csrf_token": csrf_token},
    )
    assert response.status_code == 200
    assert response.get_json()["data"]["acknowledged"] is True


def test_csrf_token_is_bound_to_session_cookie(app):
    client_a = app.test_client()
    client_b = app.test_client()

    token_a = client_a.get("/api/session").get_json()["data"]["csrf_token"]
    token_b = client_b.get("/api/session").get_json()["data"]["csrf_token"]
    assert token_a != token_b

    wrong = client_b.post(
        "/api/mode",
        json={"mode": "A"},
        headers={"X-CSRF-Token": token_a},
    )
    assert wrong.status_code == 400
    assert wrong.get_json()["error"]["code"] == "csrf_failed"

    right = client_b.post(
        "/api/mode",
        json={"mode": "A"},
        headers={"X-CSRF-Token": token_b},
    )
    assert right.status_code == 200


def test_cross_origin_post_is_rejected_even_with_valid_token(client, csrf_headers):
    evil = client.post(
        "/api/mode",
        json={"mode": "A"},
        headers={**csrf_headers, "Origin": "http://evil.example"},
    )
    assert evil.status_code == 400
    error = evil.get_json()["error"]
    assert error["code"] == "csrf_failed"
    assert "Origin" in error["message"]

    local = client.post(
        "/api/mode",
        json={"mode": "A"},
        headers={**csrf_headers, "Origin": "http://localhost"},
    )
    assert local.status_code == 200


def test_security_headers_on_api_and_root(client):
    api = client.get("/api/health")
    root = client.get("/")

    for response in (api, root):
        headers = response.headers
        assert headers["X-Content-Type-Options"] == "nosniff"
        assert headers["X-Frame-Options"] == "DENY"
        assert headers["Referrer-Policy"] == "no-referrer"
        assert "camera=()" in headers["Permissions-Policy"]
        csp = headers["Content-Security-Policy"]
        assert "default-src 'self'" in csp
        assert "frame-ancestors 'none'" in csp
        assert "object-src 'none'" in csp

    assert api.headers["Cache-Control"] == "no-store"


def test_untrusted_host_header_is_rejected(client):
    response = client.get("/api/health", base_url="http://evil.example")
    assert response.status_code == 400
    assert response.is_json
    assert response.get_json()["error"]["code"] == "bad_request"

    allowed = client.get("/api/health", base_url="http://127.0.0.1:5000")
    assert allowed.status_code == 200
    localhost = client.get("/api/health", base_url="http://localhost:5000")
    assert localhost.status_code == 200


def test_404_and_405_return_structured_json(client):
    not_found = client.get("/api/tidak-ada")
    assert not_found.status_code == 404
    assert not_found.get_json()["error"]["code"] == "not_found"

    method_not_allowed = client.put("/api/health")
    assert method_not_allowed.status_code == 405
    assert method_not_allowed.get_json()["error"]["code"] == "method_not_allowed"

    unknown_post = client.post("/api/tidak-ada")
    assert unknown_post.status_code == 404
    assert unknown_post.get_json()["error"]["code"] == "not_found"


def test_payload_too_large_returns_413(app, client, csrf_headers):
    app.config["MAX_CONTENT_LENGTH"] = 64
    response = client.post(
        "/api/mode",
        json={"mode": "A", "padding": "x" * 200},
        headers=csrf_headers,
    )
    assert response.status_code == 413
    assert response.get_json()["error"]["code"] == "payload_too_large"


def test_internal_error_handler_hides_details(app, client):
    app.config["PROPAGATE_EXCEPTIONS"] = False

    @app.get("/api/_uji-error")
    def _uji_error():
        raise RuntimeError("rahasia-internal-123")

    response = client.get("/api/_uji-error")
    assert response.status_code == 500
    body = response.get_data(as_text=True)
    assert "rahasia-internal-123" not in body
    assert "Traceback" not in body
    assert response.get_json()["error"] == {
        "code": "internal_error",
        "message": "Terjadi kesalahan internal pada server.",
    }


@pytest.mark.parametrize(
    ("body", "content_type"),
    [
        ("{bukan json", "application/json"),
        ('["B"]', "application/json"),
        ("mode=A", "application/x-www-form-urlencoded"),
    ],
)
def test_invalid_json_body_returns_validation_error(
    client, csrf_headers, body, content_type
):
    response = client.post(
        "/api/mode",
        data=body,
        content_type=content_type,
        headers=csrf_headers,
    )
    assert response.status_code == 422
    error = response.get_json()["error"]
    assert error["code"] == "validation_error"
    assert "_body" in error["fields"]


def test_sql_injection_attempt_in_query_does_not_execute(client):
    response = client.get("/api/events?event_type=security_warning%27%20OR%20%271%27%3D%271")
    assert response.status_code == 422
    assert "event_type" in response.get_json()["error"]["fields"]
    assert client.get("/api/events").status_code == 200

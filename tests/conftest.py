"""Fixture bersama untuk tes backend WiFi Guardian."""

from __future__ import annotations

from pathlib import Path

import pytest

from app import create_app
from app.core.config import AppConfig

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEST_SECRET_KEY = "test-secret-key-" + "a" * 48


@pytest.fixture
def app(tmp_path):
    """Aplikasi dengan database SQLite terisolasi di direktori sementara."""

    config = AppConfig(base_dir=PROJECT_ROOT, data_dir=tmp_path / "data")
    application = create_app(
        config,
        {
            "TESTING": True,
            "SECRET_KEY": TEST_SECRET_KEY,
        },
    )
    yield application


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def csrf_token(client):
    response = client.get("/api/session")
    assert response.status_code == 200
    return response.get_json()["data"]["csrf_token"]


@pytest.fixture
def csrf_headers(csrf_token):
    return {"X-CSRF-Token": csrf_token}


@pytest.fixture
def mode_b(client, csrf_headers):
    response = client.post(
        "/api/mode",
        json={"mode": "B", "confirmation": "SAYA MENGERTI"},
        headers=csrf_headers,
    )
    assert response.status_code == 200
    return response.get_json()["data"]


@pytest.fixture
def mode_c(client, csrf_headers):
    response = client.post(
        "/api/mode",
        json={"mode": "C", "confirmation": "SIMULASI TERISOLASI"},
        headers=csrf_headers,
    )
    assert response.status_code == 200
    return response.get_json()["data"]

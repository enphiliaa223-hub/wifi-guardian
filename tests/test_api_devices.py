"""Tes endpoint inventaris perangkat, validasi, dan event terkait."""

from __future__ import annotations

import pytest


def _device_payload(**overrides):
    payload = {
        "mac": "AA:BB:CC:DD:EE:01",
        "ip": "192.168.1.10",
        "hostname": "laptop-uji",
        "label": "Laptop Uji",
        "device_type": "laptop",
        "is_authorized": True,
    }
    payload.update(overrides)
    return payload


def test_devices_require_mode_b_in_mode_a(client, csrf_headers):
    assert client.get("/api/devices").status_code == 403
    assert client.get("/api/devices/1").status_code == 403

    response = client.post(
        "/api/devices", json=_device_payload(), headers=csrf_headers
    )
    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "mode_forbidden"


def test_devices_are_blocked_in_mode_c(client, mode_c):
    response = client.get("/api/devices")
    assert response.status_code == 403
    assert response.get_json()["error"]["code"] == "mode_forbidden"


def test_create_device_normalizes_mac_and_records_event(client, csrf_headers, mode_b):
    payload = _device_payload(mac="aa-bb-cc-dd-ee-ff")
    response = client.post("/api/devices", json=payload, headers=csrf_headers)
    assert response.status_code == 201
    assert response.headers["Cache-Control"] == "no-store"

    device = response.get_json()["data"]
    assert device["device_key"] == "mac:AA:BB:CC:DD:EE:FF"
    assert device["mac"] == "AA:BB:CC:DD:EE:FF"
    assert device["ip"] == "192.168.1.10"
    assert device["label"] == "Laptop Uji"
    assert device["source"] == "manual"
    assert device["status"] == "online"
    assert device["is_gateway"] is False
    assert device["is_self"] is False
    assert device["is_authorized"] is True
    assert device["notes"] is None
    for field in ("first_seen", "last_seen", "created_at", "updated_at"):
        assert device[field].endswith("Z")

    events = client.get("/api/events?event_type=device_appeared").get_json()["data"]
    assert len(events) == 1
    assert events[0]["related_device_id"] == device["id"]
    assert events[0]["severity"] == "info"
    assert events[0]["metadata"]["device_id"] == device["id"]
    assert events[0]["metadata"]["mac"] == "AA:BB:CC:DD:EE:FF"


def test_create_device_with_ip_only(client, csrf_headers, mode_b):
    response = client.post(
        "/api/devices",
        json={
            "ip": "192.168.1.50",
            "label": "Kamera IP",
            "device_type": "iot",
            "source": "passive",
            "is_authorized": False,
        },
        headers=csrf_headers,
    )
    assert response.status_code == 201
    device = response.get_json()["data"]
    assert device["device_key"] == "ip:192.168.1.50"
    assert device["mac"] is None
    assert device["source"] == "passive"
    assert device["is_authorized"] is False


def test_duplicate_device_returns_conflict(client, csrf_headers, mode_b):
    first = client.post(
        "/api/devices", json=_device_payload(), headers=csrf_headers
    )
    assert first.status_code == 201

    duplicate = client.post(
        "/api/devices",
        json=_device_payload(ip="192.168.1.99"),
        headers=csrf_headers,
    )
    assert duplicate.status_code == 409
    error = duplicate.get_json()["error"]
    assert error["code"] == "device_exists"
    assert "mac" in error["fields"]
    assert client.get("/api/devices").get_json()["meta"]["total"] == 1


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"hostname": "tanpa-identitas"}, "mac"),
        ({"mac": None}, "mac"),
        ({"mac": "ZZ:BB:CC:DD:EE:01"}, "mac"),
        ({"mac": 12345}, "mac"),
        ({"ip": "999.168.1.10"}, "ip"),
        ({"ip": 12345}, "ip"),
        ({"mac": "AA:BB:CC:DD:EE:01", "device_type": "toaster"}, "device_type"),
        ({"mac": "AA:BB:CC:DD:EE:01", "source": "satelit"}, "source"),
        ({"mac": "AA:BB:CC:DD:EE:01", "status": "tidur"}, "status"),
        ({"mac": "AA:BB:CC:DD:EE:01", "is_gateway": "ya"}, "is_gateway"),
        ({"mac": "AA:BB:CC:DD:EE:01", "is_self": 1}, "is_self"),
        ({"mac": "AA:BB:CC:DD:EE:01", "is_authorized": "true"}, "is_authorized"),
        ({"mac": "AA:BB:CC:DD:EE:01", "label": 123}, "label"),
        ({"mac": "AA:BB:CC:DD:EE:01", "label": "x" * 81}, "label"),
        ({"mac": "AA:BB:CC:DD:EE:01", "hostname": "x" * 254}, "hostname"),
        ({"mac": "AA:BB:CC:DD:EE:01", "notes": "x" * 501}, "notes"),
        ({"mac": "AA:BB:CC:DD:EE:01", "extra": "tidak dikenal"}, "extra"),
    ],
)
def test_create_device_validation_errors(
    client, csrf_headers, mode_b, payload, field
):
    response = client.post("/api/devices", json=payload, headers=csrf_headers)
    assert response.status_code == 422
    error = response.get_json()["error"]
    assert error["code"] == "validation_error"
    assert field in error["fields"]
    assert client.get("/api/devices").get_json()["meta"]["total"] == 0


def test_list_devices_ordering_filters_and_pagination(client, csrf_headers, mode_b):
    phone = client.post(
        "/api/devices",
        json=_device_payload(
            mac="AA:BB:CC:DD:EE:03",
            ip="192.168.1.12",
            label="Ponsel",
            device_type="phone",
        ),
        headers=csrf_headers,
    ).get_json()["data"]
    gateway = client.post(
        "/api/devices",
        json=_device_payload(
            mac="AA:BB:CC:DD:EE:02",
            ip="192.168.1.1",
            label="Router",
            device_type="router",
            is_gateway=True,
        ),
        headers=csrf_headers,
    ).get_json()["data"]
    local = client.post(
        "/api/devices",
        json=_device_payload(
            mac="AA:BB:CC:DD:EE:01",
            ip="192.168.1.20",
            label="Komputer Ini",
            device_type="computer",
            is_self=True,
        ),
        headers=csrf_headers,
    ).get_json()["data"]

    listed = client.get("/api/devices").get_json()
    assert [item["id"] for item in listed["data"]] == [
        local["id"],
        gateway["id"],
        phone["id"],
    ]
    assert listed["meta"] == {
        "count": 3,
        "total": 3,
        "limit": 100,
        "offset": 0,
    }

    patched = client.patch(
        f"/api/devices/{gateway['id']}",
        json={"status": "offline"},
        headers=csrf_headers,
    )
    assert patched.status_code == 200

    only_phones = client.get("/api/devices?device_type=phone").get_json()
    assert [item["id"] for item in only_phones["data"]] == [phone["id"]]
    assert only_phones["meta"]["total"] == 1

    only_offline = client.get("/api/devices?status=offline").get_json()
    assert [item["id"] for item in only_offline["data"]] == [gateway["id"]]

    only_online = client.get("/api/devices?status=online").get_json()
    assert [item["id"] for item in only_online["data"]] == [local["id"], phone["id"]]
    assert only_online["meta"]["total"] == 2

    page = client.get("/api/devices?limit=2&offset=1").get_json()
    assert [item["id"] for item in page["data"]] == [gateway["id"], phone["id"]]
    assert page["meta"] == {
        "count": 2,
        "total": 3,
        "limit": 2,
        "offset": 1,
    }


@pytest.mark.parametrize(
    ("query", "field"),
    [
        ("status=rusak", "status"),
        ("device_type=toaster", "device_type"),
        ("limit=0", "limit"),
        ("limit=501", "limit"),
        ("limit=abc", "limit"),
        ("offset=-1", "offset"),
        ("limit=1%3BDROP%20TABLE%20devices", "limit"),
    ],
)
def test_list_devices_rejects_invalid_query_parameters(
    client, mode_b, query, field
):
    response = client.get(f"/api/devices?{query}")
    assert response.status_code == 422
    assert field in response.get_json()["error"]["fields"]
    assert client.get("/api/devices").status_code == 200


def test_get_device_detail_and_not_found(client, csrf_headers, mode_b):
    created = client.post(
        "/api/devices", json=_device_payload(), headers=csrf_headers
    ).get_json()["data"]

    detail = client.get(f"/api/devices/{created['id']}")
    assert detail.status_code == 200
    assert detail.get_json()["data"]["id"] == created["id"]

    missing = client.get("/api/devices/999999")
    assert missing.status_code == 404
    assert missing.get_json()["error"]["code"] == "device_not_found"


def test_patch_device_lifecycle_and_events(client, csrf_headers, mode_b):
    created = client.post(
        "/api/devices",
        json=_device_payload(mac="AA:BB:CC:DD:EE:09", ip="192.168.1.19"),
        headers=csrf_headers,
    ).get_json()["data"]
    device_id = created["id"]

    renamed = client.patch(
        f"/api/devices/{device_id}",
        json={"label": "Ponsel Baru"},
        headers=csrf_headers,
    )
    assert renamed.status_code == 200
    assert renamed.get_json()["data"]["label"] == "Ponsel Baru"
    updated_events = client.get(
        "/api/events?event_type=device_updated&limit=1"
    ).get_json()["data"]
    assert updated_events[0]["related_device_id"] == device_id
    assert updated_events[0]["metadata"]["changed_fields"] == ["label"]

    cleared = client.patch(
        f"/api/devices/{device_id}",
        json={"label": None},
        headers=csrf_headers,
    )
    assert cleared.status_code == 200
    assert cleared.get_json()["data"]["label"] is None
    assert (
        client.get("/api/events?event_type=device_updated").get_json()["meta"]["total"]
        == 2
    )

    offline = client.patch(
        f"/api/devices/{device_id}",
        json={"status": "offline"},
        headers=csrf_headers,
    )
    assert offline.status_code == 200
    assert offline.get_json()["data"]["status"] == "offline"
    disappeared = client.get(
        "/api/events?event_type=device_disappeared"
    ).get_json()["data"]
    assert len(disappeared) == 1
    assert disappeared[0]["severity"] == "warning"
    assert disappeared[0]["metadata"]["previous_status"] == "online"
    assert disappeared[0]["metadata"]["status"] == "offline"

    online = client.patch(
        f"/api/devices/{device_id}",
        json={"status": "online"},
        headers=csrf_headers,
    )
    assert online.status_code == 200
    assert online.get_json()["data"]["status"] == "online"
    appeared = client.get("/api/events?event_type=device_appeared&limit=1").get_json()[
        "data"
    ]
    assert appeared[0]["related_device_id"] == device_id
    assert appeared[0]["metadata"]["status"] == "online"

    flags = client.patch(
        f"/api/devices/{device_id}",
        json={"is_gateway": True, "is_authorized": False},
        headers=csrf_headers,
    )
    assert flags.status_code == 200
    data = flags.get_json()["data"]
    assert data["is_gateway"] is True
    assert data["is_authorized"] is False


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({}, "_body"),
        ({"mac": "AA:BB:CC:DD:EE:77"}, "mac"),
        ({"unknown": "x"}, "unknown"),
        ({"status": "tidur"}, "status"),
        ({"device_type": "toaster"}, "device_type"),
        ({"is_self": "true"}, "is_self"),
        ({"is_gateway": 1}, "is_gateway"),
        ({"label": 123}, "label"),
        ({"notes": "x" * 501}, "notes"),
    ],
)
def test_patch_device_validation_errors(
    client, csrf_headers, mode_b, changes, field
):
    created = client.post(
        "/api/devices", json=_device_payload(), headers=csrf_headers
    ).get_json()["data"]
    response = client.patch(
        f"/api/devices/{created['id']}", json=changes, headers=csrf_headers
    )
    assert response.status_code == 422
    error = response.get_json()["error"]
    assert error["code"] == "validation_error"
    assert field in error["fields"]


def test_patch_missing_device_returns_not_found(client, csrf_headers, mode_b):
    response = client.patch(
        "/api/devices/999999", json={"label": "Tidak Ada"}, headers=csrf_headers
    )
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "device_not_found"


def test_delete_device_records_event_and_removes_device(client, csrf_headers, mode_b):
    created = client.post(
        "/api/devices", json=_device_payload(), headers=csrf_headers
    ).get_json()["data"]
    device_id = created["id"]

    deleted = client.delete(f"/api/devices/{device_id}", headers=csrf_headers)
    assert deleted.status_code == 200
    body = deleted.get_json()["data"]
    assert body["id"] == device_id
    assert body["deleted"] is True
    assert body["device"]["id"] == device_id

    assert client.get(f"/api/devices/{device_id}").status_code == 404
    assert client.get("/api/devices").get_json()["meta"]["total"] == 0

    removed = client.get("/api/events?event_type=device_removed").get_json()["data"]
    assert len(removed) == 1
    assert removed[0]["related_device_id"] is None
    assert removed[0]["metadata"]["device_id"] == device_id

    appeared = client.get("/api/events?event_type=device_appeared").get_json()["data"]
    assert len(appeared) == 1
    assert appeared[0]["related_device_id"] is None

    again = client.delete(f"/api/devices/{device_id}", headers=csrf_headers)
    assert again.status_code == 404
    assert again.get_json()["error"]["code"] == "device_not_found"


def test_sql_injection_text_is_stored_as_plain_data(client, csrf_headers, mode_b):
    malicious_label = "x'); DROP TABLE devices;--"
    response = client.post(
        "/api/devices",
        json=_device_payload(label=malicious_label),
        headers=csrf_headers,
    )
    assert response.status_code == 201
    assert response.get_json()["data"]["label"] == malicious_label

    listed = client.get("/api/devices")
    assert listed.status_code == 200
    assert listed.get_json()["meta"]["total"] == 1

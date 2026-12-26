"""Tes endpoint API inspeksi/monitoring jaringan Tahap 5."""

from __future__ import annotations

from app.services import network_inspector


def _fake_inspection():
    return {
        "captured_at": "2026-01-01T00:00:00Z",
        "interfaces": [
            {"name": "eth0", "mac": "08:00:27:CB:D5:37", "operstate": "up", "is_up": True, "is_loopback": False, "is_wireless": False, "mtu": 1500,
             "ipv4": [{"address": "10.0.2.15", "prefixlen": 24, "subnet": "10.0.2.0/24", "is_private": True}], "ipv6_count": 0}
        ],
        "interface_subnets": [{"interface": "eth0", "ip": "10.0.2.15", "subnet": "10.0.2.0/24", "is_private": True}],
        "default_gateway": {"gateway": "10.0.2.2", "interface": "eth0", "metric": 100, "source": "test", "is_private": True},
        "dns_servers": [{"address": "1.1.1.1", "type": "ipv4", "is_private": False, "is_loopback": False, "is_global": True, "scope": "publik/global", "note": "DNS publik bukan kesalahan otomatis."}],
        "wifi": {"adapter_present": False, "interfaces": [], "connected": False},
        "connection": {"status": "connected", "active_interface_count": 1, "has_default_gateway": True},
        "educational_notes": [{"topic": "DNS", "message": "DNS publik bukan kesalahan otomatis."}],
    }


def test_network_inspection_requires_mode_b(client):
    resp = client.get("/api/network/inspection")
    assert resp.status_code == 403
    assert resp.get_json()["error"]["code"] == "mode_forbidden"


def test_network_inspection_returns_data_in_mode_b(client, mode_b, monkeypatch):
    monkeypatch.setattr(network_inspector, "inspect_local_network", lambda: _fake_inspection())
    monkeypatch.setattr(network_inspector, "collect_neighbors", lambda: [
        {"ip": "10.0.2.2", "mac": "52:54:00:12:35:02", "interface": "eth0", "state": "REACHABLE", "is_private": True}
    ])
    resp = client.get("/api/network/inspection")
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["inspection"]["default_gateway"]["gateway"] == "10.0.2.2"
    assert data["inspection"]["wifi"]["adapter_present"] is False
    assert data["neighbor_summary"]["in_scope_candidates"] >= 1
    assert any("bukan kesalahan otomatis" in n["note"].lower() for n in data["inspection"]["dns_servers"])


def test_monitor_refresh_requires_csrf_and_mode_b(client, mode_b, csrf_headers, monkeypatch):
    monkeypatch.setattr(network_inspector, "inspect_local_network", lambda: _fake_inspection())
    monkeypatch.setattr(network_inspector, "collect_neighbors", lambda: [])

    # tanpa CSRF
    resp = client.post("/api/network/monitor/refresh", json={})
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "csrf_failed"

    # mode A ditolak
    client.post("/api/mode", json={"mode": "A"}, headers=csrf_headers)
    resp2 = client.post("/api/network/monitor/refresh", json={}, headers=csrf_headers)
    assert resp2.status_code == 403
    assert resp2.get_json()["error"]["code"] == "mode_forbidden"


def test_monitor_refresh_and_status(client, mode_b, csrf_headers, monkeypatch):
    monkeypatch.setattr(network_inspector, "inspect_local_network", lambda: _fake_inspection())
    monkeypatch.setattr(network_inspector, "collect_neighbors", lambda: [
        {"ip": "10.0.2.2", "mac": "52:54:00:12:35:02", "interface": "eth0", "state": "REACHABLE", "is_private": True}
    ])

    # authorize scope
    auth = client.put("/api/network/scope", json={"subnet": "10.0.2.0/24", "confirm": True}, headers=csrf_headers)
    assert auth.status_code == 200

    resp = client.post("/api/network/monitor/refresh", json={}, headers=csrf_headers)
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["summary"]["in_scope_candidates"] >= 1
    assert "changes" in data

    status = client.get("/api/network/monitor/status")
    assert status.status_code == 200
    sdata = status.get_json()["data"]
    assert sdata["monitoring_enabled"] is True
    assert sdata["last_snapshot"] is not None

    # perangkat pasif masuk inventaris
    devices = client.get("/api/devices")
    assert devices.status_code == 200
    ips = [d["ip"] for d in devices.get_json()["data"]]
    assert "10.0.2.2" in ips

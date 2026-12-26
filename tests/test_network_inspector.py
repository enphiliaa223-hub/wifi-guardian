"""Tes inspeksi jaringan pasif dan monitoring Tahap 5."""

from __future__ import annotations

from app.services import device_service, event_service, network_inspector, settings_service


def _fake_inspection(
    *,
    gateway="10.0.2.2",
    dns=None,
    iface_up=True,
    connection_status="connected",
):
    if dns is None:
        dns = [
            {"address": "192.168.1.1", "type": "ipv4", "is_private": True, "is_loopback": False, "is_global": False, "scope": "lokal/privat", "note": "DNS lokal."},
            {"address": "1.1.1.1", "type": "ipv4", "is_private": False, "is_loopback": False, "is_global": True, "scope": "publik/global", "note": "DNS publik bukan kesalahan otomatis."},
        ]
    return {
        "captured_at": "2026-01-01T00:00:00Z",
        "interfaces": [
            {
                "name": "lo",
                "mac": None,
                "operstate": "unknown",
                "is_up": True,
                "is_loopback": True,
                "is_wireless": False,
                "mtu": 65536,
                "ipv4": [{"address": "127.0.0.1", "prefixlen": 8, "subnet": "127.0.0.0/8", "is_private": False}],
                "ipv6_count": 1,
            },
            {
                "name": "eth0",
                "mac": "08:00:27:CB:D5:37",
                "operstate": "up" if iface_up else "down",
                "is_up": bool(iface_up),
                "is_loopback": False,
                "is_wireless": False,
                "mtu": 1500,
                "ipv4": [{"address": "10.0.2.15", "prefixlen": 24, "subnet": "10.0.2.0/24", "is_private": True}],
                "ipv6_count": 0,
            },
        ],
        "interface_subnets": [{"interface": "eth0", "ip": "10.0.2.15", "subnet": "10.0.2.0/24", "is_private": True}],
        "default_gateway": {"gateway": gateway, "interface": "eth0", "metric": 100, "source": "test", "is_private": True} if gateway else None,
        "dns_servers": dns,
        "wifi": {"adapter_present": False, "interfaces": [], "connected": False},
        "connection": {"status": connection_status, "active_interface_count": 1 if iface_up else 0, "has_default_gateway": bool(gateway)},
        "educational_notes": [
            {"topic": "Gateway", "message": "Penjelasan gateway."},
            {"topic": "DNS", "message": "DNS publik bukan kesalahan otomatis."},
        ],
    }


def test_inspect_local_network_handles_missing_wifi(monkeypatch):
    monkeypatch.setattr(network_inspector, "collect_interfaces", lambda: [
        {"name": "lo", "mac": None, "operstate": "unknown", "is_up": True, "is_loopback": True, "is_wireless": False, "mtu": 65536, "ipv4": [], "ipv6_count": 0},
        {"name": "eth0", "mac": "08:00:27:CB:D5:37", "operstate": "up", "is_up": True, "is_loopback": False, "is_wireless": False, "mtu": 1500, "ipv4": [{"address": "10.0.2.15", "prefixlen": 24, "subnet": "10.0.2.0/24", "network": "10.0.2.0", "netmask": "255.255.255.0", "broadcast": "10.0.2.255", "is_private": True}], "ipv6_count": 0},
    ])
    monkeypatch.setattr(network_inspector, "collect_default_gateway", lambda: {"gateway": "10.0.2.2", "interface": "eth0", "metric": 100, "source": "test", "is_private": True})
    monkeypatch.setattr(network_inspector, "_parse_resolv_conf", lambda path="/etc/resolv.conf": [{"address": "1.1.1.1", "type": "ipv4"}])

    data = network_inspector.inspect_local_network()

    assert data["wifi"]["adapter_present"] is False
    assert data["connection"]["status"] == "connected"
    assert data["default_gateway"]["gateway"] == "10.0.2.2"
    assert data["dns_servers"][0]["address"] == "1.1.1.1"
    assert data["dns_servers"][0]["is_global"] is True
    assert any("bukan kesalahan otomatis" in n["note"].lower() for n in data["dns_servers"])
    assert any(n["topic"] == "Adaptor Wi-Fi" for n in data["educational_notes"])


def test_run_monitor_pass_syncs_neighbors_and_records_events(app, monkeypatch):
    monkeypatch.setattr(network_inspector, "inspect_local_network", lambda: _fake_inspection())
    monkeypatch.setattr(network_inspector, "collect_neighbors", lambda: [
        {"ip": "10.0.2.2", "mac": "52:54:00:12:35:02", "interface": "eth0", "state": "REACHABLE", "is_private": True},
        {"ip": "10.0.2.20", "mac": "08:00:27:AA:BB:CC", "interface": "eth0", "state": "STALE", "is_private": True},
    ])

    with app.app_context():
        # Mode B + otorisasi scope
        from app.services import mode_service
        mode_service.switch_mode("B", "SAYA MENGERTI")
        mode_service.authorize_network_scope("10.0.2.0/24", True)

        result = network_inspector.run_monitor_pass()
        assert result["summary"]["in_scope_candidates"] >= 2
        assert result["summary"]["events_recorded"] >= 1

        devices, total = device_service.list_devices(limit=100)
        ips = {d["ip"] for d in devices}
        assert "10.0.2.2" in ips
        assert "10.0.2.20" in ips
        gateway = [d for d in devices if d["ip"] == "10.0.2.2"][0]
        assert gateway["is_gateway"] is True
        assert gateway["source"] == "passive"

        events, _ = event_service.list_events(limit=200)
        types = [e["event_type"] for e in events]
        assert "device_appeared" in types
        assert "network_scope_authorized" in types


def test_run_monitor_pass_detects_gateway_dns_connection_and_device_lost(app, monkeypatch):
    with app.app_context():
        from app.services import mode_service
        mode_service.switch_mode("B", "SAYA MENGERTI")
        mode_service.authorize_network_scope("10.0.2.0/24", True)

        # snapshot awal
        monkeypatch.setattr(network_inspector, "inspect_local_network", lambda: _fake_inspection(gateway="10.0.2.2", connection_status="connected"))
        monkeypatch.setattr(network_inspector, "collect_neighbors", lambda: [
            {"ip": "10.0.2.2", "mac": "52:54:00:12:35:02", "interface": "eth0", "state": "REACHABLE", "is_private": True},
            {"ip": "10.0.2.20", "mac": "08:00:27:AA:BB:CC", "interface": "eth0", "state": "REACHABLE", "is_private": True},
        ])
        network_inspector.run_monitor_pass()

        # perubahan: gateway, dns, koneksi, device hilang
        monkeypatch.setattr(network_inspector, "inspect_local_network", lambda: _fake_inspection(
            gateway="10.0.2.99",
            dns=[{"address": "8.8.8.8", "type": "ipv4", "is_private": False, "is_loopback": False, "is_global": True, "scope": "publik/global", "note": "DNS publik."}],
            connection_status="disconnected",
            iface_up=False,
        ))
        monkeypatch.setattr(network_inspector, "collect_neighbors", lambda: [
            {"ip": "10.0.2.2", "mac": "52:54:00:12:35:02", "interface": "eth0", "state": "REACHABLE", "is_private": True},
        ])
        result = network_inspector.run_monitor_pass()

        kinds = {c["kind"] for c in result["changes"]}
        assert "gateway_changed" in kinds
        assert "dns_changed" in kinds
        assert "connection_changed" in kinds

        events, _ = event_service.list_events(limit=200)
        types = [e["event_type"] for e in events]
        assert "gateway_changed" in types
        assert "dns_changed" in types
        assert "connection_lost" in types
        assert "device_disappeared" in types

        devices, _ = device_service.list_devices(limit=100)
        missing = [d for d in devices if d["ip"] == "10.0.2.20"][0]
        assert missing["status"] == "offline"


def test_monitor_pass_requires_mode_b(app, monkeypatch):
    monkeypatch.setattr(network_inspector, "inspect_local_network", lambda: _fake_inspection())
    monkeypatch.setattr(network_inspector, "collect_neighbors", lambda: [])
    with app.app_context():
        # default Mode A
        try:
            network_inspector.run_monitor_pass()
            assert False, "harusnya ditolak"
        except Exception as exc:
            assert "Mode B" in str(exc) or "tidak diizinkan" in str(exc).lower()

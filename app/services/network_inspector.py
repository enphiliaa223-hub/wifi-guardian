"""Inspeksi jaringan lokal pasif dan sinkronisasi inventaris Mode B.

Modul ini hanya membaca status lokal (interface, route, DNS, neighbor table)
melalui berkas /proc/sys atau perintah baca-only `ip -j`. Modul ini TIDAK:
- memindai jaringan / ping sweep,
- menangkap paket,
- melakukan ARP spoofing / deauthentication,
- mengubah konfigurasi jaringan,
- menjalankan perintah sudo,
- login ke router.
"""

from __future__ import annotations

import json
import os
import socket
import sqlite3
import subprocess
from datetime import datetime, timezone
from ipaddress import IPv4Address, IPv4Interface, IPv4Network, ip_address, ip_network
from pathlib import Path
from typing import Any

from ..core.constants import DEVICE_SOURCES, DEVICE_STATUSES
from ..core.errors import ForbiddenError
from ..core.modes import SafetyGuard
from ..core.time_utils import utc_now
from ..core.validators import is_private_home_network, parse_ipv4_cidr
from ..db import get_db, transaction
from . import mode_service, settings_service
from .event_service import insert_event

SNAPSHOT_KEY = "network_monitor_snapshot"

# Batas aman agar event/metadata tidak membesar.
_MAX_NEIGHBORS = 512
_MAX_INTERFACES = 64
_MAX_DNS = 16
_MAX_EVENTS_PER_PASS = 40


def _now_iso() -> str:
    return utc_now()


def _safe_read_text(path: str | Path) -> str | None:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _run_json_command(args: list[str], *, timeout: float = 2.0) -> Any | None:
    try:
        completed = subprocess.run(
            args,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    raw = (completed.stdout or "").strip()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def _is_loopback_name(name: str) -> bool:
    return name == "lo"


def _is_wireless_interface(name: str, sys_root: str | Path = "/sys") -> bool:
    base = Path(sys_root) / "class" / "net" / name
    if (base / "wireless").exists():
        return True
    phy = base / "phy80211"
    if phy.exists():
        return True
    # /proc/net/wireless memuat nama interface wireless (jika ada).
    proc_wireless = _safe_read_text("/proc/net/wireless") or ""
    for line in proc_wireless.splitlines()[2:]:
        if ":" not in line:
            continue
        iface = line.split(":", 1)[0].strip()
        if iface == name:
            return True
    return False


def _read_interface_operstate(name: str, sys_root: str | Path = "/sys") -> str:
    text = _safe_read_text(Path(sys_root) / "class" / "net" / name / "operstate")
    return (text or "").strip().lower() or "unknown"


def _read_interface_mac(name: str, sys_root: str | Path = "/sys") -> str | None:
    text = _safe_read_text(Path(sys_root) / "class" / "net" / name / "address")
    value = (text or "").strip().lower()
    if not value or value == "00:00:00:00:00:00":
        return None
    # normalisasi ke format AA:BB:...
    parts = value.split(":")
    if len(parts) != 6:
        return value
    return ":".join(part.upper().zfill(2) for part in parts)


def _read_interface_mtu(name: str, sys_root: str | Path = "/sys") -> int | None:
    text = _safe_read_text(Path(sys_root) / "class" / "net" / name / "mtu")
    try:
        return int((text or "").strip())
    except ValueError:
        return None


def _parse_proc_route() -> list[dict[str, Any]]:
    """Fallback parser untuk /proc/net/route (IPv4)."""
    content = _safe_read_text("/proc/net/route")
    if not content:
        return []
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    if len(lines) < 2:
        return []
    routes: list[dict[str, Any]] = []
    for line in lines[1:]:
        parts = line.split()
        if len(parts) < 11:
            continue
        iface, dest_hex, gw_hex, flags_hex, _refcnt, _use, metric, mask_hex = parts[:8]
        try:
            flags = int(flags_hex, 16)
            dest = socket.inet_ntoa(bytes.fromhex(dest_hex)[::-1])
            gateway = socket.inet_ntoa(bytes.fromhex(gw_hex)[::-1])
            mask = socket.inet_ntoa(bytes.fromhex(mask_hex)[::-1])
            metric_val = int(metric)
        except (ValueError, OSError):
            continue
        routes.append(
            {
                "iface": iface,
                "destination": dest,
                "gateway": gateway,
                "mask": mask,
                "flags": flags,
                "metric": metric_val,
            }
        )
    return routes


def _parse_resolv_conf(path: str | Path = "/etc/resolv.conf") -> list[dict[str, str]]:
    content = _safe_read_text(path) or ""
    servers: list[dict[str, str]] = []
    seen: set[str] = set()
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.lower().startswith("nameserver"):
            parts = line.split()
            if len(parts) < 2:
                continue
            raw = parts[1].strip()
            if raw in seen:
                continue
            seen.add(raw)
            kind = "unknown"
            try:
                addr = ip_address(raw)
                kind = "ipv6" if addr.version == 6 else "ipv4"
            except ValueError:
                pass
            servers.append({"address": raw, "type": kind})
            if len(servers) >= _MAX_DNS:
                break
    return servers


def _collect_interfaces_via_ip() -> list[dict[str, Any]] | None:
    data = _run_json_command(["ip", "-j", "addr"])
    if not isinstance(data, list):
        return None
    interfaces: list[dict[str, Any]] = []
    for item in data[:_MAX_INTERFACES]:
        if not isinstance(item, dict):
            continue
        name = str(item.get("ifname") or "").strip()
        if not name:
            continue
        mac = str(item.get("address") or "").strip().upper() or None
        if mac == "00:00:00:00:00:00":
            mac = None
        operstate = str(item.get("operstate") or "unknown").lower()
        flags = item.get("flags") if isinstance(item.get("flags"), list) else []
        mtu = item.get("mtu") if isinstance(item.get("mtu"), int) else None
        ipv4: list[dict[str, Any]] = []
        ipv6: list[dict[str, str]] = []
        for addr in item.get("addr_info", []) if isinstance(item.get("addr_info"), list) else []:
            if not isinstance(addr, dict):
                continue
            family = str(addr.get("family") or "")
            local = str(addr.get("local") or "").strip()
            prefixlen = addr.get("prefixlen")
            if not local or not isinstance(prefixlen, int):
                continue
            if family == "inet":
                try:
                    iface = IPv4Interface(f"{local}/{prefixlen}")
                except ValueError:
                    continue
                network = iface.network
                ipv4.append(
                    {
                        "address": str(iface.ip),
                        "prefixlen": prefixlen,
                        "subnet": str(network),
                        "network": str(network.network_address),
                        "netmask": str(network.netmask),
                        "broadcast": str(network.broadcast_address),
                        "is_private": is_private_home_network(network),
                    }
                )
            elif family == "inet6":
                scope = str(addr.get("scope") or "")
                ipv6.append({"address": local, "prefixlen": str(prefixlen), "scope": scope})
        interfaces.append(
            {
                "name": name,
                "mac": mac,
                "operstate": operstate,
                "is_up": operstate in {"up", "unknown"} and "UP" in flags or operstate == "up",
                "is_loopback": _is_loopback_name(name) or "LOOPBACK" in flags,
                "is_wireless": _is_wireless_interface(name),
                "mtu": mtu,
                "ipv4": ipv4,
                "ipv6_count": len(ipv6),
            }
        )
    return interfaces


def _collect_interfaces_fallback() -> list[dict[str, Any]]:
    root = Path("/sys/class/net")
    interfaces: list[dict[str, Any]] = []
    if not root.is_dir():
        return interfaces
    for entry in sorted(root.iterdir())[:_MAX_INTERFACES]:
        name = entry.name
        operstate = _read_interface_operstate(name)
        mac = _read_interface_mac(name)
        mtu = _read_interface_mtu(name)
        is_loopback = _is_loopback_name(name)
        interfaces.append(
            {
                "name": name,
                "mac": mac,
                "operstate": operstate,
                "is_up": operstate == "up",
                "is_loopback": is_loopback,
                "is_wireless": _is_wireless_interface(name),
                "mtu": mtu,
                "ipv4": [],
                "ipv6_count": 0,
            }
        )
    return interfaces


def collect_interfaces() -> list[dict[str, Any]]:
    interfaces = _collect_interfaces_via_ip()
    if interfaces is None:
        interfaces = _collect_interfaces_fallback()
    # Pastikan flag is_wireless konsisten (ip -j tidak memberitahu wireless).
    for item in interfaces:
        item["is_wireless"] = bool(item.get("is_wireless")) or _is_wireless_interface(str(item.get("name") or ""))
        # normalisasi is_up
        oper = str(item.get("operstate") or "").lower()
        item["is_up"] = oper == "up"
    interfaces.sort(key=lambda x: (0 if not x.get("is_loopback") else 1, str(x.get("name") or "")))
    return interfaces

def _collect_default_gateway_via_ip() -> dict[str, Any] | None:
    data = _run_json_command(["ip", "-j", "route", "show", "default"])
    if not isinstance(data, list):
        return None
    # pilih route default IPv4 pertama yang punya gateway
    for item in data:
        if not isinstance(item, dict):
            continue
        gateway = str(item.get("gateway") or "").strip()
        dev = str(item.get("dev") or "").strip()
        if not gateway or not dev:
            continue
        # abaikan IPv6 default (::/0) yang tidak relevan untuk inspeksi IPv4 tahap ini
        dst = str(item.get("dst") or "")
        if dst not in ("default", "0.0.0.0/0"):
            # ip -j route show default biasanya dst default
            pass
        try:
            gw_addr = ip_address(gateway)
        except ValueError:
            continue
        if gw_addr.version != 4:
            continue
        metric = item.get("metric")
        return {
            "gateway": gateway,
            "interface": dev,
            "metric": metric if isinstance(metric, int) else None,
            "source": "ip_route",
        }
    return None


def _collect_default_gateway_fallback() -> dict[str, Any] | None:
    best: dict[str, Any] | None = None
    for route in _parse_proc_route():
        dest = route.get("destination")
        mask = route.get("mask")
        gateway = str(route.get("gateway") or "")
        iface = str(route.get("iface") or "")
        flags = int(route.get("flags") or 0)
        if dest != "0.0.0.0" or mask != "0.0.0.0":
            continue
        if not gateway or gateway == "0.0.0.0":
            continue
        # flag RTF_GATEWAY (0x2)
        if not (flags & 0x2):
            continue
        candidate = {
            "gateway": gateway,
            "interface": iface,
            "metric": route.get("metric") if isinstance(route.get("metric"), int) else None,
            "source": "proc_route",
        }
        if best is None or (candidate.get("metric") or 999999) < (best.get("metric") or 999999):
            best = candidate
    return best


def collect_default_gateway() -> dict[str, Any] | None:
    gateway = _collect_default_gateway_via_ip()
    if gateway is None:
        gateway = _collect_default_gateway_fallback()
    if gateway is None:
        return None
    # tambahkan info apakah gateway berada di subnet privat lokal interface terkait
    gateway["is_private"] = False
    try:
        gw_ip = ip_address(str(gateway.get("gateway")))
        gateway["is_private"] = gw_ip.is_private
    except ValueError:
        pass
    return gateway


def _collect_neighbors_via_ip() -> list[dict[str, Any]] | None:
    data = _run_json_command(["ip", "-j", "neigh", "show"])
    if not isinstance(data, list):
        return None
    neighbors: list[dict[str, Any]] = []
    for item in data[:_MAX_NEIGHBORS]:
        if not isinstance(item, dict):
            continue
        ip_value = str(item.get("dst") or "").strip()
        dev = str(item.get("dev") or "").strip()
        lladdr = str(item.get("lladdr") or "").strip().upper() or None
        state_raw = item.get("state")
        if isinstance(state_raw, list):
            state = ",".join(str(s) for s in state_raw)
        else:
            state = str(state_raw or "")
        if not ip_value or not dev:
            continue
        try:
            ip_obj = ip_address(ip_value)
        except ValueError:
            continue
        if ip_obj.version != 4:
            continue
        neighbors.append(
            {
                "ip": ip_value,
                "mac": lladdr,
                "interface": dev,
                "state": state,
                "is_private": ip_obj.is_private,
            }
        )
    return neighbors


def _collect_neighbors_fallback() -> list[dict[str, Any]]:
    content = _safe_read_text("/proc/net/arp") or ""
    neighbors: list[dict[str, Any]] = []
    for line in content.splitlines()[1:]:
        parts = line.split()
        if len(parts) < 6:
            continue
        ip_value, _hw_type, flags, mac, _mask, dev = parts[:6]
        if mac == "00:00:00:00:00:00":
            mac_norm = None
        else:
            mac_norm = mac.upper()
        try:
            ip_obj = ip_address(ip_value)
        except ValueError:
            continue
        if ip_obj.version != 4:
            continue
        state = "REACHABLE" if flags == "0x2" else "STALE"
        neighbors.append(
            {
                "ip": ip_value,
                "mac": mac_norm,
                "interface": dev,
                "state": state,
                "is_private": ip_obj.is_private,
            }
        )
        if len(neighbors) >= _MAX_NEIGHBORS:
            break
    return neighbors


def collect_neighbors() -> list[dict[str, Any]]:
    neighbors = _collect_neighbors_via_ip()
    if neighbors is None:
        neighbors = _collect_neighbors_fallback()
    # dedup berdasarkan (interface, ip)
    seen: set[tuple[str, str]] = set()
    out: list[dict[str, Any]] = []
    for n in neighbors:
        key = (str(n.get("interface")), str(n.get("ip")))
        if key in seen:
            continue
        seen.add(key)
        out.append(n)
    return out


def _interface_ipv4_networks(interfaces: list[dict[str, Any]]) -> dict[str, list[IPv4Network]]:
    mapping: dict[str, list[IPv4Network]] = {}
    for item in interfaces:
        name = str(item.get("name") or "")
        nets: list[IPv4Network] = []
        for addr in item.get("ipv4", []) if isinstance(item.get("ipv4"), list) else []:
            subnet = str((addr or {}).get("subnet") or "")
            try:
                nets.append(IPv4Network(subnet, strict=False))
            except ValueError:
                continue
        mapping[name] = nets
    return mapping


def _detect_wifi_status(interfaces: list[dict[str, Any]]) -> dict[str, Any]:
    wifi_ifaces = [i for i in interfaces if i.get("is_wireless")]
    present = len(wifi_ifaces) > 0
    connected = any(bool(i.get("is_up")) and i.get("ipv4") for i in wifi_ifaces)
    return {
        "adapter_present": present,
        "interfaces": [
            {
                "name": i.get("name"),
                "operstate": i.get("operstate"),
                "is_up": bool(i.get("is_up")),
                "ipv4_count": len(i.get("ipv4") or []),
            }
            for i in wifi_ifaces
        ],
        "connected": connected,
    }


def _assess_connection(interfaces: list[dict[str, Any]], gateway: dict[str, Any] | None) -> dict[str, Any]:
    non_loopback_up = [
        i for i in interfaces
        if not i.get("is_loopback") and i.get("is_up") and i.get("ipv4")
    ]
    has_gateway = gateway is not None and bool(gateway.get("gateway"))
    status = "connected" if (non_loopback_up and has_gateway) else ("limited" if non_loopback_up else "disconnected")
    return {
        "status": status,
        "active_interface_count": len(non_loopback_up),
        "has_default_gateway": has_gateway,
    }


def _educational_notes(gateway: dict[str, Any] | None, dns_servers: list[dict[str, str]], wifi: dict[str, Any]) -> list[dict[str, str]]:
    notes: list[dict[str, str]] = []
    notes.append({
        "topic": "Alamat IP & Subnet",
        "message": "Alamat IP mengidentifikasi perangkat Anda di jaringan lokal. Subnet (CIDR) menentukan rentang alamat yang dianggap satu jaringan; perangkat di luar subnet biasanya diakses lewat gateway.",
    })
    notes.append({
        "topic": "Gateway",
        "message": "Gateway default adalah pintu keluar jaringan lokal menuju jaringan lain/internet. Jika gateway berubah tanpa Anda sadari, lalu lintas bisa diarahkan ke perangkat yang salah.",
    })
    notes.append({
        "topic": "DNS",
        "message": "DNS menerjemahkan nama domain menjadi alamat IP. DNS di luar subnet lokal tidak otomatis berbahaya (misalnya DNS publik), tetapi perubahan DNS yang tidak dikenali patut diperiksa.",
    })
    notes.append({
        "topic": "Neighbor Table (Pasif)",
        "message": "Tabel neighbor/ARP berisi perangkat yang pernah berkomunikasi dengan perangkat ini. Ini sumber inventaris pasif: tidak ada pemindaian aktif dan tidak ada paket yang disuntikkan.",
    })
    if not wifi.get("adapter_present"):
        notes.append({
            "topic": "Adaptor Wi-Fi",
            "message": "Tidak ada adaptor Wi-Fi yang terdeteksi. Ini normal pada perangkat berkabel/VM. Inspeksi tetap bisa berjalan untuk antarmuka yang tersedia.",
        })
    else:
        notes.append({
            "topic": "Wi-Fi",
            "message": "Adaptor Wi-Fi terdeteksi. WiFi Guardian hanya membaca status lokal secara pasif; tidak melakukan deauthentication, handshake capture, atau serangan Wi-Fi.",
        })
    # konteks gateway/DNS aktual
    if gateway is None:
        notes.append({"topic": "Status Gateway", "message": "Gateway default tidak ditemukan. Perangkat mungkin tidak terhubung ke jaringan luar, atau rute belum tersedia."})
    if not dns_servers:
        notes.append({"topic": "Status DNS", "message": "Server DNS tidak terbaca dari /etc/resolv.conf. Resolusi nama domain bisa terganggu."})
    return notes

def inspect_local_network(*, resolv_path: str | Path = "/etc/resolv.conf") -> dict[str, Any]:
    """Baca kondisi jaringan lokal saat ini secara pasif (tanpa side effect DB)."""
    interfaces = collect_interfaces()
    gateway = collect_default_gateway()
    dns_servers = _parse_resolv_conf(resolv_path)
    wifi = _detect_wifi_status(interfaces)
    connection = _assess_connection(interfaces, gateway)

    # tambahkan ringkasan subnet interface non-loopback
    interface_subnets: list[dict[str, str]] = []
    for iface in interfaces:
        if iface.get("is_loopback"):
            continue
        for addr in iface.get("ipv4", []) or []:
            interface_subnets.append(
                {
                    "interface": str(iface.get("name")),
                    "ip": str(addr.get("address")),
                    "subnet": str(addr.get("subnet")),
                    "is_private": bool(addr.get("is_private")),
                }
            )

    # anotasi DNS: privat/lokal atau publik - ini informasi, bukan kesalahan.
    dns_annotated: list[dict[str, Any]] = []
    for item in dns_servers:
        addr_text = item.get("address", "")
        info: dict[str, Any] = {"address": addr_text, "type": item.get("type", "unknown")}
        try:
            addr = ip_address(addr_text)
            info["is_private"] = bool(addr.is_private)
            info["is_loopback"] = bool(addr.is_loopback)
            info["is_global"] = bool(addr.is_global)
            info["scope"] = (
                "lokal/privat" if (addr.is_private or addr.is_loopback)
                else ("publik/global" if addr.is_global else "khusus")
            )
            info["note"] = (
                "DNS berada di jaringan lokal/host."
                if (addr.is_private or addr.is_loopback)
                else "DNS berada di luar subnet lokal; ini umum (mis. DNS publik) dan bukan kesalahan otomatis."
            )
        except ValueError:
            info["is_private"] = False
            info["is_loopback"] = False
            info["is_global"] = False
            info["scope"] = "tidak diketahui"
            info["note"] = "Format alamat DNS tidak dapat diparse."
        dns_annotated.append(info)

    return {
        "captured_at": _now_iso(),
        "interfaces": interfaces,
        "interface_subnets": interface_subnets,
        "default_gateway": gateway,
        "dns_servers": dns_annotated,
        "wifi": wifi,
        "connection": connection,
        "educational_notes": _educational_notes(gateway, dns_annotated, wifi),
    }


def _snapshot_payload(inspection: dict[str, Any], neighbors: list[dict[str, Any]]) -> dict[str, Any]:
    gateway = inspection.get("default_gateway") or {}
    dns = [str(d.get("address")) for d in inspection.get("dns_servers", []) if isinstance(d, dict)]
    iface_states = []
    for iface in inspection.get("interfaces", []) or []:
        if not isinstance(iface, dict):
            continue
        iface_states.append(
            {
                "name": iface.get("name"),
                "operstate": iface.get("operstate"),
                "is_up": bool(iface.get("is_up")),
                "ipv4": [a.get("address") for a in (iface.get("ipv4") or []) if isinstance(a, dict)],
            }
        )
    iface_states.sort(key=lambda x: str(x.get("name") or ""))
    neighbor_keys = []
    for n in neighbors:
        mac = (n.get("mac") or "").upper() or None
        ip = str(n.get("ip") or "")
        iface = str(n.get("interface") or "")
        key = f"mac:{mac}" if mac else f"ip:{iface}:{ip}"
        neighbor_keys.append({"key": key, "ip": ip, "mac": mac, "interface": iface})
    neighbor_keys.sort(key=lambda x: (x["key"], x["ip"]))
    return {
        "version": 1,
        "captured_at": inspection.get("captured_at"),
        "gateway": {
            "gateway": gateway.get("gateway"),
            "interface": gateway.get("interface"),
        },
        "dns_servers": dns,
        "connection": inspection.get("connection", {}),
        "interfaces": iface_states,
        "neighbors": neighbor_keys,
    }


def _load_snapshot(connection: sqlite3.Connection) -> dict[str, Any] | None:
    row = connection.execute(
        "SELECT snapshot_json FROM network_snapshots WHERE snapshot_key = ?",
        (SNAPSHOT_KEY,),
    ).fetchone()
    if row is None:
        return None
    try:
        payload = json.loads(row["snapshot_json"])
    except (TypeError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def _save_snapshot(connection: sqlite3.Connection, payload: dict[str, Any], *, now: str) -> None:
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    connection.execute(
        """
        INSERT INTO network_snapshots (snapshot_key, snapshot_json, captured_at, updated_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(snapshot_key) DO UPDATE SET
            snapshot_json = excluded.snapshot_json,
            captured_at = excluded.captured_at,
            updated_at = excluded.updated_at
        """,
        (SNAPSHOT_KEY, raw, now, now),
    )

def _allowed_networks_for_sync(interfaces: list[dict[str, Any]], settings: dict[str, str]) -> list[IPv4Network]:
    subnet = str(settings.get("authorized_home_subnet") or "").strip()
    networks: list[IPv4Network] = []
    if subnet:
        try:
            networks.append(parse_ipv4_cidr(subnet))
            return networks
        except Exception:
            networks = []
    # fallback: subnet privat interface non-loopback yang sedang up
    for iface in interfaces:
        if iface.get("is_loopback") or not iface.get("is_up"):
            continue
        for addr in iface.get("ipv4", []) or []:
            raw = str((addr or {}).get("subnet") or "")
            try:
                net = IPv4Network(raw, strict=False)
            except ValueError:
                continue
            if is_private_home_network(net):
                networks.append(net)
    # dedup
    uniq: list[IPv4Network] = []
    seen: set[str] = set()
    for net in networks:
        key = str(net)
        if key in seen:
            continue
        seen.add(key)
        uniq.append(net)
    return uniq


def _ip_in_networks(ip_text: str, networks: list[IPv4Network]) -> bool:
    try:
        ip_obj = IPv4Address(ip_text)
    except ValueError:
        return False
    return any(ip_obj in net for net in networks)


def _normalize_mac(mac: str | None) -> str | None:
    if not mac:
        return None
    value = mac.strip().upper().replace("-", ":")
    parts = value.split(":")
    if len(parts) != 6:
        return None
    try:
        normalized = ":".join(f"{int(p, 16):02X}" for p in parts)
    except ValueError:
        return None
    if normalized == "00:00:00:00:00:00":
        return None
    return normalized


def _neighbor_is_candidate(neighbor: dict[str, Any], networks: list[IPv4Network], interface_name_set: set[str]) -> bool:
    ip_text = str(neighbor.get("ip") or "").strip()
    iface = str(neighbor.get("interface") or "").strip()
    if not ip_text or not iface:
        return False
    if iface not in interface_name_set:
        # hanya interface yang terlihat pada inspeksi lokal
        pass
    try:
        ip_obj = IPv4Address(ip_text)
    except ValueError:
        return False
    if ip_obj.is_loopback or ip_obj.is_multicast or ip_obj.is_unspecified:
        return False
    # batasi ke jaringan lokal yang diizinkan
    if not _ip_in_networks(ip_text, networks):
        return False
    # abaikan alamat network/broadcast untuk subnet /31-/32 tidak relevan; untuk umum aman
    return True


def _device_display_name(row: sqlite3.Row | dict[str, Any]) -> str:
    return (
        (row["label"] if isinstance(row, sqlite3.Row) else row.get("label"))
        or (row["hostname"] if isinstance(row, sqlite3.Row) else row.get("hostname"))
        or (row["ip"] if isinstance(row, sqlite3.Row) else row.get("ip"))
        or (row["mac"] if isinstance(row, sqlite3.Row) else row.get("mac"))
        or (row["device_key"] if isinstance(row, sqlite3.Row) else row.get("device_key"))
        or "Perangkat"
    )


def _build_observed_neighbors(
    neighbors: list[dict[str, Any]],
    interfaces: list[dict[str, Any]],
    settings: dict[str, str],
    *,
    gateway_ip: str | None,
    local_ips: set[str],
) -> list[dict[str, Any]]:
    networks = _allowed_networks_for_sync(interfaces, settings)
    interface_name_set = {str(i.get("name") or "") for i in interfaces}
    observed: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    for n in neighbors:
        if not _neighbor_is_candidate(n, networks, interface_name_set):
            continue
        mac = _normalize_mac(n.get("mac"))
        ip_text = str(n.get("ip") or "").strip()
        iface = str(n.get("interface") or "").strip()
        key = f"mac:{mac}" if mac else f"ip:{ip_text}"
        if key in seen_keys:
            continue
        seen_keys.add(key)
        observed.append(
            {
                "device_key": key,
                "mac": mac,
                "ip": ip_text,
                "interface": iface,
                "state": str(n.get("state") or ""),
                "is_gateway": bool(gateway_ip and ip_text == gateway_ip),
                "is_self": ip_text in local_ips,
            }
        )
    # Tambahkan gateway sebagai kandidat jika ada di subnet lokal tapi belum muncul di neighbor table.
    if gateway_ip and _ip_in_networks(gateway_ip, networks):
        key = f"ip:{gateway_ip}"
        mac_key_present = any(o.get("ip") == gateway_ip for o in observed)
        if not mac_key_present and key not in seen_keys:
            observed.append(
                {
                    "device_key": key,
                    "mac": None,
                    "ip": gateway_ip,
                    "interface": str((next((i for i in interfaces if not i.get("is_loopback") and i.get("is_up")), {}) or {}).get("name") or ""),
                    "state": "SEEN",
                    "is_gateway": True,
                    "is_self": gateway_ip in local_ips,
                }
            )
    # Tambahkan IP lokal (self) per subnet yang diotorisasi/lokal agar topologi punya node "Perangkat ini".
    for iface in interfaces:
        if iface.get("is_loopback") or not iface.get("is_up"):
            continue
        for addr in iface.get("ipv4", []) or []:
            ip_text = str((addr or {}).get("address") or "").strip()
            if not ip_text or not _ip_in_networks(ip_text, networks):
                continue
            if any(o.get("ip") == ip_text for o in observed):
                # update flag is_self pada entri yang sudah ada
                for o in observed:
                    if o.get("ip") == ip_text:
                        o["is_self"] = True
                continue
            key = f"ip:{ip_text}"
            if key in seen_keys:
                continue
            seen_keys.add(key)
            observed.append(
                {
                    "device_key": key,
                    "mac": _normalize_mac(iface.get("mac")),
                    "ip": ip_text,
                    "interface": str(iface.get("name") or ""),
                    "state": "LOCAL",
                    "is_gateway": False,
                    "is_self": True,
                }
            )
    return observed

def _upsert_observed_device(
    connection: sqlite3.Connection,
    observed: dict[str, Any],
    *,
    now: str,
    event_budget: list[int],
) -> None:
    device_key = str(observed["device_key"])
    mac = observed.get("mac")
    ip_text = observed.get("ip")
    iface = observed.get("interface")
    is_gateway = bool(observed.get("is_gateway"))
    is_self = bool(observed.get("is_self"))

    row = connection.execute(
        "SELECT * FROM devices WHERE device_key = ?",
        (device_key,),
    ).fetchone()

    # Jika device_key berbasis IP tapi ada MAC yang sama sudah terdaftar, gabungkan ke entri MAC.
    if row is None and mac:
        row = connection.execute(
            "SELECT * FROM devices WHERE mac = ? ORDER BY id ASC LIMIT 1",
            (mac,),
        ).fetchone()

    if row is None and ip_text:
        row = connection.execute(
            "SELECT * FROM devices WHERE ip = ? AND (mac IS NULL OR mac = '') ORDER BY id ASC LIMIT 1",
            (ip_text,),
        ).fetchone()

    if row is None:
        display = ip_text or mac or device_key
        try:
            cursor = connection.execute(
                """
                INSERT INTO devices (
                    device_key, mac, ip, hostname, vendor, label, device_type,
                    source, status, is_gateway, is_self, is_authorized, notes,
                    first_seen, last_seen, created_at, updated_at
                )
                VALUES (?, ?, ?, NULL, NULL, NULL, ?, 'passive', 'online', ?, ?, 1, NULL, ?, ?, ?, ?)
                """,
                (
                    device_key,
                    mac,
                    ip_text,
                    "router" if is_gateway else "unknown",
                    int(is_gateway),
                    int(is_self),
                    now,
                    now,
                    now,
                    now,
                ),
            )
        except sqlite3.IntegrityError:
            # race/duplikat - coba update baris yang ada
            row = connection.execute(
                "SELECT * FROM devices WHERE device_key = ?",
                (device_key,),
            ).fetchone()
            if row is None:
                return
        else:
            device_id = int(cursor.lastrowid)
            if event_budget[0] < _MAX_EVENTS_PER_PASS:
                insert_event(
                    connection,
                    event_type="device_appeared",
                    severity="info",
                    title="Perangkat baru terdeteksi (pasif)",
                    message=(
                        f"Perangkat {display} terdeteksi secara pasif dari neighbor table"
                        + (f" pada antarmuka {iface}." if iface else ".")
                    ),
                    source="monitoring",
                    related_device_id=device_id,
                    metadata={
                        "device_id": device_id,
                        "ip": ip_text,
                        "mac": mac,
                        "interface": iface,
                        "detection": "passive_neighbor",
                    },
                    created_at=now,
                )
                event_budget[0] += 1
            return

    # Update baris yang ada.
    old_status = row["status"]
    old_ip = row["ip"]
    old_mac = row["mac"]
    old_gateway = bool(row["is_gateway"])
    old_self = bool(row["is_self"])
    old_key = row["device_key"]

    new_mac = mac or old_mac
    new_ip = ip_text or old_ip
    # Jika punya MAC sekarang, pakai key berbasis MAC.
    new_key = f"mac:{new_mac}" if new_mac else (f"ip:{new_ip}" if new_ip else old_key)
    new_gateway = bool(is_gateway or old_gateway) if not is_gateway and old_gateway and old_ip == ip_text else bool(is_gateway)
    # untuk gateway/self, percayai observasi terbaru saat IP cocok
    if ip_text and old_ip == ip_text:
        new_gateway = bool(is_gateway)
        new_self_flag = bool(is_self)
    else:
        new_self_flag = bool(is_self or old_self)

    # Jangan turunkan gateway lama kecuali observasi jelas gateway berbeda; handled di pass terpisah.
    set_parts = [
        "mac = ?",
        "ip = ?",
        "last_seen = ?",
        "updated_at = ?",
        "status = ?",
    ]
    params: list[Any] = [new_mac, new_ip, now, now, "online"]

    # pindahkan key bila aman
    key_changed = new_key != old_key
    if key_changed:
        conflict = connection.execute(
            "SELECT id FROM devices WHERE device_key = ? AND id != ?",
            (new_key, row["id"]),
        ).fetchone()
        if conflict is None:
            set_parts.append("device_key = ?")
            params.append(new_key)
            key_changed = True
        else:
            key_changed = False

    # update gateway/self hanya jika observasi relevan (IP cocok) atau device baru jadi self/gateway
    if ip_text and old_ip == ip_text:
        set_parts.extend(["is_gateway = ?", "is_self = ?"])
        params.extend([int(new_gateway), int(new_self_flag)])
    elif is_gateway or is_self:
        if is_gateway:
            set_parts.append("is_gateway = ?")
            params.append(1)
        if is_self:
            set_parts.append("is_self = ?")
            params.append(1)

    # jangan ubah source manual; biarkan apa adanya.
    params.append(row["id"])
    connection.execute(
        f"UPDATE devices SET {', '.join(set_parts)} WHERE id = ?",
        params,
    )

    if old_status != "online" and event_budget[0] < _MAX_EVENTS_PER_PASS:
        name = _device_display_name(row)
        insert_event(
            connection,
            event_type="device_appeared",
            severity="info",
            title="Perangkat kembali terlihat (pasif)",
            message=f"Perangkat {name} kembali terlihat secara pasif pada jaringan lokal.",
            source="monitoring",
            related_device_id=int(row["id"]),
            metadata={
                "device_id": int(row["id"]),
                "ip": new_ip,
                "mac": new_mac,
                "previous_status": old_status,
                "status": "online",
                "detection": "passive_neighbor",
            },
            created_at=now,
        )
        event_budget[0] += 1

    # Laporkan perubahan IP/MAC penting.
    changes: dict[str, Any] = {}
    if old_ip != new_ip and old_ip and new_ip:
        changes["ip_from"] = old_ip
        changes["ip_to"] = new_ip
    if old_mac != new_mac and old_mac and new_mac:
        changes["mac_from"] = old_mac
        changes["mac_to"] = new_mac
    if key_changed:
        changes["device_key_from"] = old_key
        changes["device_key_to"] = new_key
    if changes and event_budget[0] < _MAX_EVENTS_PER_PASS:
        name = _device_display_name(row)
        insert_event(
            connection,
            event_type="device_updated",
            severity="warning",
            title="Identitas perangkat berubah (pasif)",
            message=f"Data identitas perangkat {name} berubah berdasarkan observasi pasif.",
            source="monitoring",
            related_device_id=int(row["id"]),
            metadata={"device_id": int(row["id"]), **changes},
            created_at=now,
        )
        event_budget[0] += 1

def _detect_changes_and_record(
    connection: sqlite3.Connection,
    previous: dict[str, Any] | None,
    current: dict[str, Any],
    *,
    now: str,
    event_budget: list[int],
) -> list[dict[str, Any]]:
    changes: list[dict[str, Any]] = []
    if previous is None:
        return changes

    prev_gateway = (previous.get("gateway") or {}) if isinstance(previous.get("gateway"), dict) else {}
    cur_gateway = (current.get("gateway") or {}) if isinstance(current.get("gateway"), dict) else {}
    prev_gw = (prev_gateway.get("gateway"), prev_gateway.get("interface"))
    cur_gw = (cur_gateway.get("gateway"), cur_gateway.get("interface"))
    if prev_gw != cur_gw and (prev_gw != (None, None) or cur_gw != (None, None)):
        severity = "warning" if prev_gw != (None, None) else "info"
        title = "Gateway default berubah" if prev_gw != (None, None) else "Gateway default terdeteksi"
        message = (
            f"Gateway berubah dari {prev_gw[0] or 'tidak ada'} ({prev_gw[1] or '-'}) "
            f"menjadi {cur_gw[0] or 'tidak ada'} ({cur_gw[1] or '-'})."
        )
        changes.append({"kind": "gateway_changed", "from": prev_gw, "to": cur_gw})
        if event_budget[0] < _MAX_EVENTS_PER_PASS:
            insert_event(
                connection,
                event_type="gateway_changed",
                severity=severity,
                title=title,
                message=message,
                source="monitoring",
                metadata={"previous_gateway": prev_gw[0], "previous_interface": prev_gw[1], "gateway": cur_gw[0], "interface": cur_gw[1]},
                created_at=now,
            )
            event_budget[0] += 1

    prev_dns = [str(x) for x in (previous.get("dns_servers") or [])]
    cur_dns = [str(x) for x in (current.get("dns_servers") or [])]
    if prev_dns != cur_dns:
        # DNS di luar subnet lokal bukan kesalahan otomatis; tetap catat sebagai info/peringatan ringan.
        severity = "warning" if prev_dns else "info"
        message = (
            "Konfigurasi DNS berubah. Periksa apakah DNS baru dikenali. "
            "DNS di luar subnet lokal tidak otomatis berbahaya (bisa DNS publik)."
        )
        changes.append({"kind": "dns_changed", "from": prev_dns, "to": cur_dns})
        if event_budget[0] < _MAX_EVENTS_PER_PASS:
            insert_event(
                connection,
                event_type="dns_changed",
                severity=severity,
                title="Konfigurasi DNS berubah",
                message=message,
                source="monitoring",
                metadata={"previous_dns": prev_dns, "current_dns": cur_dns},
                created_at=now,
            )
            event_budget[0] += 1

    prev_conn = str(((previous.get("connection") or {}) if isinstance(previous.get("connection"), dict) else {}).get("status") or "unknown")
    cur_conn = str(((current.get("connection") or {}) if isinstance(current.get("connection"), dict) else {}).get("status") or "unknown")
    if prev_conn != cur_conn:
        if cur_conn == "disconnected":
            event_type = "connection_lost"
            severity = "warning"
            title = "Koneksi jaringan lokal terputus"
            message = "Status koneksi berubah menjadi terputus (tidak ada antarmuka aktif dengan gateway)."
        elif cur_conn == "connected":
            event_type = "connection_restored"
            severity = "info"
            title = "Koneksi jaringan lokal pulih"
            message = "Status koneksi berubah menjadi terhubung."
        else:
            event_type = "security_warning"
            severity = "warning"
            title = "Status koneksi jaringan berubah"
            message = f"Status koneksi berubah dari {prev_conn} menjadi {cur_conn}."
        changes.append({"kind": "connection_changed", "from": prev_conn, "to": cur_conn})
        if event_budget[0] < _MAX_EVENTS_PER_PASS:
            insert_event(
                connection,
                event_type=event_type,
                severity=severity,
                title=title,
                message=message,
                source="monitoring",
                metadata={"previous_status": prev_conn, "current_status": cur_conn},
                created_at=now,
            )
            event_budget[0] += 1

    prev_ifaces = {
        str(i.get("name")): {"operstate": i.get("operstate"), "is_up": bool(i.get("is_up")), "ipv4": i.get("ipv4") or []}
        for i in (previous.get("interfaces") or []) if isinstance(i, dict)
    }
    cur_ifaces = {
        str(i.get("name")): {"operstate": i.get("operstate"), "is_up": bool(i.get("is_up")), "ipv4": i.get("ipv4") or []}
        for i in (current.get("interfaces") or []) if isinstance(i, dict)
    }
    if prev_ifaces != cur_ifaces:
        added = sorted(set(cur_ifaces) - set(prev_ifaces))
        removed = sorted(set(prev_ifaces) - set(cur_ifaces))
        changed = sorted(
            name for name in (set(cur_ifaces) & set(prev_ifaces))
            if prev_ifaces[name] != cur_ifaces[name]
        )
        summary_parts = []
        if added:
            summary_parts.append("baru: " + ", ".join(added))
        if removed:
            summary_parts.append("hilang: " + ", ".join(removed))
        if changed:
            summary_parts.append("berubah: " + ", ".join(changed))
        message = "Antarmuka jaringan berubah (" + "; ".join(summary_parts) + ")."
        changes.append({"kind": "interface_changed", "added": added, "removed": removed, "changed": changed})
        if event_budget[0] < _MAX_EVENTS_PER_PASS:
            insert_event(
                connection,
                event_type="interface_changed",
                severity="info",
                title="Perubahan antarmuka jaringan terdeteksi",
                message=message,
                source="monitoring",
                metadata={"added": added, "removed": removed, "changed": changed},
                created_at=now,
            )
            event_budget[0] += 1

    return changes


def _mark_missing_passive_devices_offline(
    connection: sqlite3.Connection,
    *,
    observed_keys: set[str],
    networks: list[IPv4Network],
    now: str,
    event_budget: list[int],
) -> list[int]:
    if not networks:
        return []
    rows = connection.execute(
        "SELECT * FROM devices WHERE source = 'passive' AND status = 'online'"
    ).fetchall()
    missing: list[int] = []
    for row in rows:
        ip_text = str(row["ip"] or "")
        key = str(row["device_key"] or "")
        # hanya perangkat dalam cakupan yang sedang dipantau
        in_scope = False
        if ip_text:
            in_scope = _ip_in_networks(ip_text, networks)
        if not in_scope:
            continue
        if key in observed_keys:
            continue
        # jika MAC ada dan ada observasi dengan MAC sama, jangan tandai hilang
        mac = str(row["mac"] or "").upper()
        if mac and f"mac:{mac}" in observed_keys:
            continue
        missing.append(int(row["id"]))
        connection.execute(
            "UPDATE devices SET status = 'offline', updated_at = ? WHERE id = ?",
            (now, int(row["id"])),
        )
        if event_budget[0] < _MAX_EVENTS_PER_PASS:
            insert_event(
                connection,
                event_type="device_disappeared",
                severity="warning",
                title="Perangkat tidak terlihat lagi (pasif)",
                message=f"Perangkat {_device_display_name(row)} tidak terlihat lagi pada observasi pasif terakhir.",
                source="monitoring",
                related_device_id=int(row["id"]),
                metadata={"device_id": int(row["id"]), "ip": row["ip"], "mac": row["mac"], "detection": "passive_neighbor_missing"},
                created_at=now,
            )
            event_budget[0] += 1
    return missing

def get_network_inspection() -> dict[str, Any]:
    """Inspeksi pasif read-only (tanpa menulis DB)."""
    mode = mode_service.get_current_mode()
    decision = SafetyGuard.can_inspect_network(mode)
    if not decision.allowed:
        raise ForbiddenError(decision.reason, code="mode_forbidden")

    inspection = inspect_local_network()
    settings = settings_service.read_settings()
    neighbors = collect_neighbors()
    networks = _allowed_networks_for_sync(inspection.get("interfaces", []), settings)
    gateway = inspection.get("default_gateway") or {}
    gateway_ip = str(gateway.get("gateway") or "") or None
    local_ips: set[str] = set()
    for iface in inspection.get("interfaces", []) or []:
        for addr in iface.get("ipv4", []) or []:
            ip_text = str((addr or {}).get("address") or "")
            if ip_text:
                local_ips.add(ip_text)

    observed = _build_observed_neighbors(
        neighbors,
        inspection.get("interfaces", []),
        settings,
        gateway_ip=gateway_ip,
        local_ips=local_ips,
    )
    # Jangan kirim seluruh neighbor mentah; kirim ringkasan aman.
    visible_neighbors = []
    for n in observed[:100]:
        visible_neighbors.append(
            {
                "ip": n.get("ip"),
                "mac": n.get("mac"),
                "interface": n.get("interface"),
                "state": n.get("state"),
                "is_gateway": bool(n.get("is_gateway")),
                "is_self": bool(n.get("is_self")),
            }
        )

    return {
        "mode": mode.value,
        "scope": mode_service.get_scope_state(),
        "inspection": inspection,
        "neighbor_summary": {
            "total_seen": len(neighbors),
            "in_scope_candidates": len(observed),
            "items": visible_neighbors,
            "scope_networks": [str(n) for n in networks],
            "note": "Neighbor table dibaca secara pasif. Tidak ada pemindaian aktif.",
        },
    }


def run_monitor_pass() -> dict[str, Any]:
    """Jalankan satu siklus monitoring pasif (Mode B) dan simpan hasilnya."""
    mode = mode_service.get_current_mode()
    inspect_decision = SafetyGuard.can_inspect_network(mode)
    if not inspect_decision.allowed:
        raise ForbiddenError(inspect_decision.reason, code="mode_forbidden")
    monitor_decision = SafetyGuard.can_run_monitoring(mode)
    if not monitor_decision.allowed:
        raise ForbiddenError(monitor_decision.reason, code="mode_forbidden")

    inspection = inspect_local_network()
    neighbors = collect_neighbors()
    now = _now_iso()
    settings = settings_service.read_settings()
    networks = _allowed_networks_for_sync(inspection.get("interfaces", []), settings)
    gateway = inspection.get("default_gateway") or {}
    gateway_ip = str(gateway.get("gateway") or "") or None
    local_ips: set[str] = set()
    for iface in inspection.get("interfaces", []) or []:
        for addr in iface.get("ipv4", []) or []:
            ip_text = str((addr or {}).get("address") or "")
            if ip_text:
                local_ips.add(ip_text)
    observed = _build_observed_neighbors(
        neighbors,
        inspection.get("interfaces", []),
        settings,
        gateway_ip=gateway_ip,
        local_ips=local_ips,
    )
    observed_keys = {str(o["device_key"]) for o in observed}
    # juga pertimbangkan key mac/ip alternatif agar tidak salah tandai hilang
    for o in observed:
        if o.get("mac"):
            observed_keys.add(f"mac:{o['mac']}")
        if o.get("ip"):
            observed_keys.add(f"ip:{o['ip']}")

    snapshot_payload = _snapshot_payload(inspection, neighbors)
    event_budget = [0]
    changes: list[dict[str, Any]] = []
    missing_ids: list[int] = []

    with transaction() as connection:
        previous = _load_snapshot(connection)

        # sinkronkan perangkat pasif
        for item in observed:
            _upsert_observed_device(connection, item, now=now, event_budget=event_budget)

        # Pastikan hanya gateway aktif yang ditandai gateway (berdasarkan observasi saat ini).
        if gateway_ip:
            connection.execute(
                "UPDATE devices SET is_gateway = 0, updated_at = ? WHERE is_gateway = 1 AND ip IS NOT NULL AND ip != ?",
                (now, gateway_ip),
            )

        missing_ids = _mark_missing_passive_devices_offline(
            connection,
            observed_keys=observed_keys,
            networks=networks,
            now=now,
            event_budget=event_budget,
        )

        changes = _detect_changes_and_record(
            connection,
            previous,
            snapshot_payload,
            now=now,
            event_budget=event_budget,
        )

        _save_snapshot(connection, snapshot_payload, now=now)

        # update setting monitoring_enabled timestamp context? keep existing key semantics.
        # Simpan status monitoring aktif.
        settings_service.write_setting(connection, "monitoring_enabled", "1", now=now)

    return {
        "mode": mode.value,
        "captured_at": now,
        "scope": mode_service.get_scope_state(),
        "inspection": inspection,
        "summary": {
            "neighbors_seen": len(neighbors),
            "in_scope_candidates": len(observed),
            "devices_marked_offline": len(missing_ids),
            "changes_detected": len(changes),
            "events_recorded": event_budget[0],
            "scope_networks": [str(n) for n in networks],
        },
        "changes": changes,
    }


def get_monitor_status() -> dict[str, Any]:
    mode = mode_service.get_current_mode()
    decision = SafetyGuard.can_inspect_network(mode)
    if not decision.allowed:
        raise ForbiddenError(decision.reason, code="mode_forbidden")
    connection = get_db()
    row = connection.execute(
        "SELECT snapshot_key, captured_at, updated_at FROM network_snapshots WHERE snapshot_key = ?",
        (SNAPSHOT_KEY,),
    ).fetchone()
    settings = settings_service.read_settings(connection)
    snapshot = None
    if row is not None:
        snapshot = {
            "snapshot_key": row["snapshot_key"],
            "captured_at": row["captured_at"],
            "updated_at": row["updated_at"],
        }
    return {
        "monitoring_enabled": settings.get("monitoring_enabled") == "1",
        "last_snapshot": snapshot,
        "scope": mode_service.get_scope_state(),
        "mode": mode.value,
    }

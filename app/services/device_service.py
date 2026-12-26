"""Layanan inventaris perangkat jaringan (tabel ``devices``)."""

from __future__ import annotations

import sqlite3
from typing import Any

from ..core.constants import DEVICE_SOURCES, DEVICE_STATUSES, DEVICE_TYPES
from ..core.errors import ConflictError, NotFoundError, ValidationError
from ..core.input_validation import normalize_ip_address, normalize_mac_address
from ..core.time_utils import utc_now
from ..db import get_db, transaction
from .event_service import insert_event

DEVICE_EDITABLE_FIELDS: tuple[str, ...] = (
    "hostname",
    "vendor",
    "label",
    "device_type",
    "status",
    "is_gateway",
    "is_self",
    "is_authorized",
    "notes",
)
_BOOL_FIELDS = frozenset({"is_gateway", "is_self", "is_authorized"})


def _row_to_device(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "device_key": row["device_key"],
        "mac": row["mac"],
        "ip": row["ip"],
        "hostname": row["hostname"],
        "vendor": row["vendor"],
        "label": row["label"],
        "device_type": row["device_type"],
        "source": row["source"],
        "status": row["status"],
        "is_gateway": bool(row["is_gateway"]),
        "is_self": bool(row["is_self"]),
        "is_authorized": bool(row["is_authorized"]),
        "notes": row["notes"],
        "first_seen": row["first_seen"],
        "last_seen": row["last_seen"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _display_name(row: sqlite3.Row) -> str:
    return (
        row["label"]
        or row["hostname"]
        or row["ip"]
        or row["mac"]
        or row["device_key"]
    )


def get_device(device_id: int) -> dict[str, Any]:
    row = get_db().execute("SELECT * FROM devices WHERE id = ?", (device_id,)).fetchone()
    if row is None:
        raise NotFoundError("Perangkat tidak ditemukan.", code="device_not_found")
    return _row_to_device(row)


def list_devices(
    *,
    status: str | None = None,
    device_type: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    if status is not None and status not in DEVICE_STATUSES:
        raise ValueError(f"status tidak dikenal: {status}")
    if device_type is not None and device_type not in DEVICE_TYPES:
        raise ValueError(f"device_type tidak dikenal: {device_type}")

    clauses: list[str] = []
    params: list[Any] = []
    if status is not None:
        clauses.append("status = ?")
        params.append(status)
    if device_type is not None:
        clauses.append("device_type = ?")
        params.append(device_type)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    connection = get_db()
    total = connection.execute(
        f"SELECT COUNT(*) AS total FROM devices {where_sql}", params
    ).fetchone()["total"]
    rows = connection.execute(
        f"""
        SELECT * FROM devices
        {where_sql}
        ORDER BY is_self DESC, is_gateway DESC, id ASC
        LIMIT ? OFFSET ?
        """,
        [*params, limit, offset],
    ).fetchall()
    return [_row_to_device(row) for row in rows], int(total)


def create_device(
    *,
    mac: str | None = None,
    ip: str | None = None,
    hostname: str | None = None,
    vendor: str | None = None,
    label: str | None = None,
    device_type: str = "unknown",
    source: str = "manual",
    status: str = "online",
    is_gateway: bool = False,
    is_self: bool = False,
    is_authorized: bool = True,
    notes: str | None = None,
) -> dict[str, Any]:
    normalized_mac = normalize_mac_address(mac) if mac is not None else None
    normalized_ip = normalize_ip_address(ip) if ip is not None else None

    if not normalized_mac and not normalized_ip:
        raise ValidationError(
            "Minimal satu dari 'mac' atau 'ip' wajib diisi.", field="mac"
        )
    if device_type not in DEVICE_TYPES:
        raise ValidationError("Jenis perangkat tidak dikenal.", field="device_type")
    if source not in DEVICE_SOURCES:
        raise ValidationError("Sumber perangkat tidak dikenal.", field="source")
    if status not in DEVICE_STATUSES:
        raise ValidationError("Status perangkat tidak dikenal.", field="status")

    device_key = (
        f"mac:{normalized_mac}" if normalized_mac else f"ip:{normalized_ip}"
    )
    display_name = label or hostname or normalized_ip or normalized_mac
    identity_label = (
        f"MAC {normalized_mac}" if normalized_mac else f"IP {normalized_ip}"
    )
    now = utc_now()

    with transaction() as connection:
        existing = connection.execute(
            "SELECT id FROM devices WHERE device_key = ?", (device_key,)
        ).fetchone()
        if existing is not None:
            conflict_field = "mac" if normalized_mac else "ip"
            raise ConflictError(
                "Perangkat dengan identitas tersebut sudah terdaftar.",
                code="device_exists",
                fields={conflict_field: "Sudah terdaftar di inventaris."},
            )

        try:
            cursor = connection.execute(
                """
                INSERT INTO devices (
                    device_key, mac, ip, hostname, vendor, label, device_type,
                    source, status, is_gateway, is_self, is_authorized, notes,
                    first_seen, last_seen, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    device_key,
                    normalized_mac,
                    normalized_ip,
                    hostname,
                    vendor,
                    label,
                    device_type,
                    source,
                    status,
                    int(bool(is_gateway)),
                    int(bool(is_self)),
                    int(bool(is_authorized)),
                    notes,
                    now,
                    now,
                    now,
                    now,
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise ConflictError(
                "Perangkat dengan identitas tersebut sudah terdaftar.",
                code="device_exists",
            ) from exc

        device_id = int(cursor.lastrowid)
        insert_event(
            connection,
            event_type="device_appeared",
            severity="info",
            title="Perangkat baru terdaftar",
            message=(
                f"Perangkat {display_name} ({identity_label}) ditambahkan ke inventaris."
            ),
            source="inventory",
            related_device_id=device_id,
            metadata={
                "device_id": device_id,
                "mac": normalized_mac,
                "ip": normalized_ip,
                "inventory_source": source,
            },
            created_at=now,
        )

    return get_device(device_id)


def update_device(device_id: int, changes: dict[str, Any]) -> dict[str, Any]:
    if not changes:
        raise ValidationError("Minimal satu field harus diisi.", field="_body")

    unknown = [field for field in changes if field not in DEVICE_EDITABLE_FIELDS]
    if unknown:
        raise ValidationError(
            f"Field tidak dapat diubah: {', '.join(unknown)}.", field=unknown[0]
        )

    normalized: dict[str, Any] = {}
    for field in DEVICE_EDITABLE_FIELDS:
        if field not in changes:
            continue
        value = changes[field]
        if field in _BOOL_FIELDS:
            if not isinstance(value, bool):
                raise ValidationError(
                    f"Field '{field}' harus berupa boolean.", field=field
                )
            normalized[field] = int(value)
        elif field == "device_type":
            if value not in DEVICE_TYPES:
                raise ValidationError("Jenis perangkat tidak dikenal.", field=field)
            normalized[field] = value
        elif field == "status":
            if value not in DEVICE_STATUSES:
                raise ValidationError("Status perangkat tidak dikenal.", field=field)
            normalized[field] = value
        else:
            normalized[field] = value

    now = utc_now()

    with transaction() as connection:
        old_row = connection.execute(
            "SELECT * FROM devices WHERE id = ?", (device_id,)
        ).fetchone()
        if old_row is None:
            raise NotFoundError("Perangkat tidak ditemukan.", code="device_not_found")

        changed_columns = [field for field in DEVICE_EDITABLE_FIELDS if field in normalized]
        set_parts = [f"{column} = ?" for column in changed_columns]
        params: list[Any] = [normalized[column] for column in changed_columns]

        set_parts.append("updated_at = ?")
        params.append(now)
        if normalized.get("status") == "online":
            set_parts.append("last_seen = ?")
            params.append(now)

        params.append(device_id)
        # Nama kolom berasal dari DEVICE_EDITABLE_FIELDS (daftar putih statis);
        # seluruh nilai tetap dikirim sebagai parameter terpisah.
        connection.execute(
            f"UPDATE devices SET {', '.join(set_parts)} WHERE id = ?", params
        )
        new_row = connection.execute(
            "SELECT * FROM devices WHERE id = ?", (device_id,)
        ).fetchone()

        old_status = old_row["status"]
        new_status = new_row["status"]
        name = _display_name(new_row)

        if "status" in normalized and old_status != new_status:
            if new_status == "offline":
                event_type = "device_disappeared"
                severity = "warning"
                title = "Perangkat terputus"
                message = f"Perangkat {name} berubah status menjadi offline."
            elif new_status == "online":
                event_type = "device_appeared"
                severity = "info"
                title = "Perangkat kembali online"
                message = f"Perangkat {name} kembali berstatus online."
            else:
                event_type = "device_updated"
                severity = "info"
                title = "Status perangkat tidak diketahui"
                message = f"Status perangkat {name} berubah menjadi tidak diketahui."
        else:
            event_type = "device_updated"
            severity = "info"
            title = "Data perangkat diperbarui"
            message = f"Data perangkat {name} diperbarui."

        insert_event(
            connection,
            event_type=event_type,
            severity=severity,
            title=title,
            message=message,
            source="inventory",
            related_device_id=device_id,
            metadata={
                "device_id": device_id,
                "changed_fields": changed_columns,
                "previous_status": old_status,
                "status": new_status,
            },
            created_at=now,
        )

    return get_device(device_id)


def delete_device(device_id: int) -> dict[str, Any]:
    with transaction() as connection:
        row = connection.execute(
            "SELECT * FROM devices WHERE id = ?", (device_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError("Perangkat tidak ditemukan.", code="device_not_found")

        name = _display_name(row)
        connection.execute("DELETE FROM devices WHERE id = ?", (device_id,))
        insert_event(
            connection,
            event_type="device_removed",
            severity="info",
            title="Perangkat dihapus dari inventaris",
            message=f"Perangkat {name} dihapus dari inventaris.",
            source="inventory",
            related_device_id=None,
            metadata={
                "device_id": device_id,
                "mac": row["mac"],
                "ip": row["ip"],
            },
        )
        return _row_to_device(row)

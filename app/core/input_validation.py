"""Validasi input API yang ketat dan konsisten.

Semua fungsi melempar :class:`ValidationError` dengan pesan Bahasa Indonesia
dan nama field yang bermasalah. Tidak ada fungsi di sini yang menulis ke
database atau mengakses jaringan.
"""

from __future__ import annotations

import re
from ipaddress import ip_address
from typing import Any, Iterable, Sequence

from flask import request

from .errors import ValidationError

# Objek penanda agar nilai "tidak dikirim" dapat dibedakan dari nilai None.
MISSING = object()

SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
MAC_PATTERN = re.compile(r"^[0-9A-F]{2}(?::[0-9A-F]{2}){5}$")


# ---------------------------------------------------------------------------
# Body JSON
# ---------------------------------------------------------------------------


def ensure_json_object() -> dict[str, Any]:
    """Memastikan body permintaan adalah objek JSON yang valid."""

    if not request.is_json:
        raise ValidationError(
            "Permintaan harus menggunakan Content-Type application/json.",
            field="_body",
        )

    payload = request.get_json(silent=True)
    if payload is None:
        raise ValidationError(
            "Body JSON tidak dapat dibaca atau kosong.",
            field="_body",
        )
    if not isinstance(payload, dict):
        raise ValidationError(
            "Body JSON harus berupa objek.",
            field="_body",
        )
    return payload


def ensure_allowed_fields(
    payload: dict[str, Any], allowed: Iterable[str]
) -> None:
    """Menolak field yang tidak dikenal agar kesalahan input tidak diam."""

    allowed_set = set(allowed)
    unknown = [str(key) for key in payload if key not in allowed_set]
    if unknown:
        preview = ", ".join(unknown[:5])
        raise ValidationError(
            f"Field tidak dikenal: {preview}.",
            field=unknown[0],
        )


# ---------------------------------------------------------------------------
# Helper internal
# ---------------------------------------------------------------------------


def _validate_text(
    value: str,
    field: str,
    *,
    min_length: int,
    max_length: int,
    pattern: re.Pattern[str] | None,
    multiline: bool,
) -> str:
    stripped = value.strip()
    if len(stripped) < min_length:
        raise ValidationError(
            f"Field '{field}' minimal {min_length} karakter.",
            field=field,
        )
    if len(stripped) > max_length:
        raise ValidationError(
            f"Field '{field}' maksimal {max_length} karakter.",
            field=field,
        )

    for character in stripped:
        code_point = ord(character)
        if code_point == 127 or (
            code_point < 32 and not (multiline and character in "\n\t")
        ):
            raise ValidationError(
                f"Field '{field}' mengandung karakter kontrol yang tidak diizinkan.",
                field=field,
            )

    if pattern is not None and pattern.fullmatch(stripped) is None:
        raise ValidationError(
            f"Format field '{field}' tidak valid.",
            field=field,
        )

    return stripped


# ---------------------------------------------------------------------------
# Validasi field body
# ---------------------------------------------------------------------------


def require_str(
    payload: dict[str, Any],
    field: str,
    *,
    min_length: int = 1,
    max_length: int = 255,
    pattern: re.Pattern[str] | None = None,
    multiline: bool = False,
) -> str:
    if field not in payload:
        raise ValidationError(f"Field '{field}' wajib diisi.", field=field)

    value = payload[field]
    if not isinstance(value, str):
        raise ValidationError(
            f"Field '{field}' harus berupa teks.",
            field=field,
        )

    return _validate_text(
        value,
        field,
        min_length=min_length,
        max_length=max_length,
        pattern=pattern,
        multiline=multiline,
    )


def optional_str(
    payload: dict[str, Any],
    field: str,
    *,
    default: Any = None,
    min_length: int = 1,
    max_length: int = 255,
    pattern: re.Pattern[str] | None = None,
    multiline: bool = False,
    allow_none: bool = True,
    blank_as_none: bool = False,
) -> Any:
    """Mengembalikan teks tervalidasi, ``default``, atau ``None``.

    Gunakan ``default=MISSING`` pada endpoint PATCH untuk membedakan field
    yang tidak dikirim dari field yang dikirim bernilai ``None``.
    """

    if field not in payload:
        return default

    value = payload[field]
    if value is None:
        if allow_none:
            return None
        raise ValidationError(
            f"Field '{field}' tidak boleh bernilai null.",
            field=field,
        )

    if not isinstance(value, str):
        raise ValidationError(
            f"Field '{field}' harus berupa teks.",
            field=field,
        )

    if blank_as_none and not value.strip():
        return None

    return _validate_text(
        value,
        field,
        min_length=min_length,
        max_length=max_length,
        pattern=pattern,
        multiline=multiline,
    )


def _validate_int(
    value: Any,
    field: str,
    *,
    min_value: int | None,
    max_value: int | None,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(
            f"Field '{field}' harus berupa bilangan bulat.",
            field=field,
        )
    if min_value is not None and value < min_value:
        raise ValidationError(
            f"Field '{field}' minimal bernilai {min_value}.",
            field=field,
        )
    if max_value is not None and value > max_value:
        raise ValidationError(
            f"Field '{field}' maksimal bernilai {max_value}.",
            field=field,
        )
    return value


def require_int(
    payload: dict[str, Any],
    field: str,
    *,
    min_value: int | None = None,
    max_value: int | None = None,
) -> int:
    if field not in payload:
        raise ValidationError(f"Field '{field}' wajib diisi.", field=field)
    return _validate_int(
        payload[field], field, min_value=min_value, max_value=max_value
    )


def optional_int(
    payload: dict[str, Any],
    field: str,
    *,
    default: Any = MISSING,
    min_value: int | None = None,
    max_value: int | None = None,
) -> Any:
    if field not in payload:
        return default
    return _validate_int(
        payload[field], field, min_value=min_value, max_value=max_value
    )


def require_bool(payload: dict[str, Any], field: str) -> bool:
    if field not in payload:
        raise ValidationError(f"Field '{field}' wajib diisi.", field=field)
    value = payload[field]
    if not isinstance(value, bool):
        raise ValidationError(
            f"Field '{field}' harus berupa boolean (true atau false).",
            field=field,
        )
    return value


def optional_bool(
    payload: dict[str, Any], field: str, *, default: Any = MISSING
) -> Any:
    if field not in payload:
        return default
    value = payload[field]
    if not isinstance(value, bool):
        raise ValidationError(
            f"Field '{field}' harus berupa boolean (true atau false).",
            field=field,
        )
    return value


def require_choice(
    payload: dict[str, Any],
    field: str,
    choices: Sequence[str],
    *,
    default: Any = MISSING,
) -> str:
    if field not in payload:
        if default is not MISSING:
            return default
        raise ValidationError(f"Field '{field}' wajib diisi.", field=field)

    value = payload[field]
    if not isinstance(value, str) or value not in choices:
        options = ", ".join(choices)
        raise ValidationError(
            f"Field '{field}' harus salah satu dari: {options}.",
            field=field,
        )
    return value


# ---------------------------------------------------------------------------
# Validasi format domain
# ---------------------------------------------------------------------------


def validate_slug(value: str, field: str = "slug") -> str:
    if not isinstance(value, str) or SLUG_PATTERN.fullmatch(value) is None:
        raise ValidationError(
            f"Field '{field}' harus berupa slug huruf kecil, angka, '-' atau '_' "
            "(2–64 karakter, diawali huruf/angka).",
            field=field,
        )
    return value


def normalize_mac_address(value: str, field: str = "mac") -> str:
    if not isinstance(value, str):
        raise ValidationError(
            f"Field '{field}' harus berupa teks alamat MAC.",
            field=field,
        )
    normalized = value.strip().upper().replace("-", ":")
    if MAC_PATTERN.fullmatch(normalized) is None:
        raise ValidationError(
            f"Field '{field}' harus berformat alamat MAC, misalnya AA:BB:CC:DD:EE:FF.",
            field=field,
        )
    return normalized


def normalize_ip_address(value: str, field: str = "ip") -> str:
    if not isinstance(value, str):
        raise ValidationError(
            f"Field '{field}' harus berupa teks alamat IP.",
            field=field,
        )
    try:
        return str(ip_address(value.strip()))
    except ValueError as exc:
        raise ValidationError(
            f"Field '{field}' bukan alamat IP yang valid.",
            field=field,
        ) from exc


# ---------------------------------------------------------------------------
# Query string
# ---------------------------------------------------------------------------


def parse_query_int(
    name: str,
    default: int,
    *,
    min_value: int | None = None,
    max_value: int | None = None,
) -> int:
    raw = request.args.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValidationError(
            f"Parameter query '{name}' harus berupa bilangan bulat.",
            field=name,
        ) from exc
    return _validate_int(
        value, name, min_value=min_value, max_value=max_value
    )


def parse_query_bool(name: str, default: bool | None = None) -> bool | None:
    raw = request.args.get(name)
    if raw is None:
        return default
    normalized = raw.strip().lower()
    if normalized in ("true", "1"):
        return True
    if normalized in ("false", "0"):
        return False
    raise ValidationError(
        f"Parameter query '{name}' harus bernilai true atau false.",
        field=name,
    )


def parse_query_choice(
    name: str,
    choices: Sequence[str],
    *,
    default: str | None = None,
) -> str | None:
    raw = request.args.get(name)
    if raw is None:
        return default
    if raw not in choices:
        options = ", ".join(choices)
        raise ValidationError(
            f"Parameter query '{name}' harus salah satu dari: {options}.",
            field=name,
        )
    return raw

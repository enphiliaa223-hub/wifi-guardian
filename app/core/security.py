"""Keamanan sesi, perlindungan CSRF, dan header keamanan HTTP.

Mekanisme CSRF memakai synchronizer token: token acak disimpan di session
cookie yang ditandatangani Flask dan wajib dikirim ulang melalui header
``X-CSRF-Token`` (atau field form ``csrf_token``) pada setiap permintaan yang
mengubah data.
"""

from __future__ import annotations

import hmac
import secrets
from urllib.parse import urlsplit

from flask import Flask, request, session

from .errors import CSRFError

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
CSRF_SESSION_KEY = "_csrf_token"
CSRF_HEADER_NAMES = ("X-CSRF-Token", "X-CSRFToken")
CSRF_FORM_FIELD = "csrf_token"

CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "img-src 'self' data:; "
    "style-src 'self' 'unsafe-inline'; "
    "script-src 'self'; "
    "connect-src 'self'; "
    "font-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'; "
    "form-action 'self'"
)


def get_csrf_token() -> str:
    """Mengambil atau membuat token CSRF untuk sesi saat ini."""

    token = session.get(CSRF_SESSION_KEY)
    if not isinstance(token, str) or len(token) < 32:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    session.permanent = True
    return token


def _submitted_csrf_token() -> str | None:
    for header_name in CSRF_HEADER_NAMES:
        header_value = request.headers.get(header_name)
        if header_value and header_value.strip():
            return header_value.strip()

    # Form HTML biasa (misalnya pada tahap antarmuka berikutnya).
    if request.mimetype in (
        "application/x-www-form-urlencoded",
        "multipart/form-data",
    ):
        form_value = request.form.get(CSRF_FORM_FIELD)
        if form_value and form_value.strip():
            return form_value.strip()

    return None


def _origin_matches_local_host() -> bool:
    """Menolak header Origin yang tidak sesuai host aplikasi lokal."""

    origin = request.headers.get("Origin")
    if not origin:
        return True

    parsed = urlsplit(origin)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    return parsed.netloc.lower() == request.host.lower()


def init_app(app: Flask) -> None:
    """Memasang perlindungan CSRF dan header keamanan pada aplikasi."""

    @app.before_request
    def protect_against_csrf():
        # Tidak ada handler yang akan dijalankan untuk 404/405, jadi biarkan
        # handler error HTTP yang memberikan respons yang tepat.
        if request.endpoint is None or request.routing_exception is not None:
            return None
        if request.method in SAFE_METHODS:
            return None

        if not _origin_matches_local_host():
            raise CSRFError(
                "Origin permintaan tidak sesuai dengan host aplikasi lokal."
            )

        expected = session.get(CSRF_SESSION_KEY)
        submitted = _submitted_csrf_token()
        if (
            not isinstance(expected, str)
            or not expected
            or not submitted
            or not hmac.compare_digest(expected, submitted)
        ):
            raise CSRFError()
        return None

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()",
        )
        response.headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

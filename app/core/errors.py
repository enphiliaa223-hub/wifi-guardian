"""Kesalahan aplikasi dan penanganan error JSON yang konsisten."""

from __future__ import annotations

from typing import Any

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException


class AppError(Exception):
    """Kesalahan aplikasi yang aman ditampilkan kepada pengguna."""

    status_code = 400
    code = "bad_request"
    default_message = "Permintaan tidak dapat diproses."

    def __init__(
        self,
        message: str | None = None,
        *,
        status_code: int | None = None,
        code: str | None = None,
        fields: dict[str, str] | None = None,
    ) -> None:
        self.message = message or self.default_message
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code
        self.fields = dict(fields) if fields else {}
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        error: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.fields:
            error["fields"] = self.fields
        return {"error": error}


class ValidationError(AppError):
    """Input pengguna tidak valid."""

    status_code = 422
    code = "validation_error"
    default_message = "Data yang dikirim tidak valid."

    def __init__(
        self,
        message: str | None = None,
        *,
        field: str | None = None,
        fields: dict[str, str] | None = None,
    ) -> None:
        merged = dict(fields) if fields else {}
        final_message = message or self.default_message
        if field is not None:
            merged.setdefault(field, final_message)
        super().__init__(final_message, fields=merged)


class ForbiddenError(AppError):
    """Aksi ditolak oleh kebijakan keselamatan atau izin."""

    status_code = 403
    code = "forbidden"
    default_message = "Aksi ini tidak diizinkan."


class NotFoundError(AppError):
    """Sumber daya tidak ditemukan."""

    status_code = 404
    code = "not_found"
    default_message = "Sumber daya tidak ditemukan."


class ConflictError(AppError):
    """Sumber daya bertentangan dengan data yang sudah ada."""

    status_code = 409
    code = "conflict"
    default_message = "Data bertentangan dengan data yang sudah ada."


class CSRFError(AppError):
    """Token CSRF tidak ada atau tidak cocok."""

    status_code = 400
    code = "csrf_failed"
    default_message = (
        "Token CSRF tidak ada atau tidak valid. Muat ulang sesi melalui "
        "GET /api/session lalu kirim token pada header X-CSRF-Token."
    )


_HTTP_ERROR_MESSAGES: dict[int, tuple[str, str]] = {
    400: ("bad_request", "Permintaan tidak valid."),
    401: ("unauthorized", "Permintaan memerlukan autentikasi."),
    403: ("forbidden", "Akses ditolak."),
    404: ("not_found", "Sumber daya tidak ditemukan."),
    405: ("method_not_allowed", "Metode HTTP tidak diizinkan untuk endpoint ini."),
    409: ("conflict", "Permintaan bertentangan dengan kondisi saat ini."),
    413: ("payload_too_large", "Ukuran permintaan melebihi batas yang diizinkan."),
    415: ("unsupported_media_type", "Tipe media permintaan tidak didukung."),
    429: ("too_many_requests", "Terlalu banyak permintaan."),
}


def register_error_handlers(app: Flask) -> None:
    """Mendaftarkan handler error agar semua respons error berupa JSON aman."""

    @app.errorhandler(AppError)
    def handle_app_error(error: AppError):
        response = jsonify(error.to_dict())
        response.status_code = error.status_code
        return response

    @app.errorhandler(HTTPException)
    def handle_http_exception(error: HTTPException):
        status = error.code or 500
        code, message = _HTTP_ERROR_MESSAGES.get(
            status,
            (
                "http_error",
                "Permintaan tidak dapat diproses.",
            ),
        )
        response = jsonify({"error": {"code": code, "message": message}})
        response.status_code = status
        return response

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        # Detail teknis hanya masuk log server, tidak pernah dikirim ke klien.
        app.logger.exception("Kesalahan internal tidak tertangani: %s", error)
        response = jsonify(
            {
                "error": {
                    "code": "internal_error",
                    "message": "Terjadi kesalahan internal pada server.",
                }
            }
        )
        response.status_code = 500
        return response

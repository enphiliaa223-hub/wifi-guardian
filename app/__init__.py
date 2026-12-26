"""Factory aplikasi WiFi Guardian.

Modul ini menyiapkan aplikasi Flask, database SQLite, keamanan sesi,
blueprint API JSON, dan halaman antarmuka web. Tidak ada pemindaian jaringan,
penangkapan paket, thread pemantauan, atau operasi sistem berhak istimewa
yang dijalankan di sini.
"""

from __future__ import annotations

import os
import secrets
from datetime import timedelta
from typing import Any, Mapping

from flask import Flask

from . import db
from .core import security
from .core.config import APP_NAME, APP_TAGLINE, AppConfig, ConfigError
from .core.errors import register_error_handlers

__version__ = "0.1.0"

MIN_SECRET_KEY_LENGTH = 32


def _load_secret_key() -> str:
    """Memuat secret key dari lingkungan atau membuat yang acak per proses."""

    configured = os.environ.get("WIFI_GUARDIAN_SECRET_KEY")
    if configured is not None and configured.strip():
        secret = configured.strip()
        if len(secret) < MIN_SECRET_KEY_LENGTH:
            raise ConfigError(
                f"WIFI_GUARDIAN_SECRET_KEY minimal {MIN_SECRET_KEY_LENGTH} karakter."
            )
        return secret
    return secrets.token_hex(32)


def _register_blueprints(app: Flask) -> None:
    from .routes.api_crypto import bp as crypto_bp
    from .routes.api_devices import bp as devices_bp
    from .routes.api_events import bp as events_bp
    from .routes.api_labs import bp as labs_bp
    from .routes.api_learning import bp as learning_bp
    from .routes.api_network import bp as network_bp
    from .routes.api_reports import bp as reports_bp
    from .routes.api_system import bp as system_bp
    from .routes.web import bp as web_bp

    for blueprint in (
        system_bp,
        crypto_bp,
        devices_bp,
        events_bp,
        labs_bp,
        learning_bp,
        network_bp,
        reports_bp,
        web_bp,
    ):
        app.register_blueprint(blueprint)


def create_app(
    app_config: AppConfig | None = None,
    test_config: Mapping[str, Any] | None = None,
) -> Flask:
    """Membuat instance aplikasi Flask yang siap melayani API lokal.

    Parameter ``test_config`` hanya untuk pengujian; nilai seperti ``TESTING``,
    ``SECRET_KEY``, atau ``DATABASE`` dapat ditimpa sebelum database
    diinisialisasi.
    """

    config = app_config or AppConfig.from_env()
    config.ensure_runtime_dirs()

    app = Flask(
        __name__,
        template_folder=str(config.templates_dir),
        static_folder=str(config.static_dir),
        static_url_path="/static",
    )

    app.config.from_mapping(
        APP_CONFIG=config,
        DATABASE=str(config.database_path),
        MAX_CONTENT_LENGTH=config.max_pcap_upload_bytes,
        SECRET_KEY=_load_secret_key(),
        SESSION_COOKIE_NAME="wifi_guardian_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        # Aplikasi hanya dilayani lewat HTTP loopback lokal, bukan HTTPS publik.
        SESSION_COOKIE_SECURE=False,
        PERMANENT_SESSION_LIFETIME=timedelta(hours=2),
        SESSION_REFRESH_EACH_REQUEST=True,
        TRUSTED_HOSTS=["127.0.0.1", "localhost", "::1", "[::1]"],
    )

    if test_config:
        app.config.update(dict(test_config))

    app.json.ensure_ascii = False
    app.json.sort_keys = False

    db.init_app(app)
    security.init_app(app)
    register_error_handlers(app)
    _register_blueprints(app)

    with app.app_context():
        db.init_db()

    return app


__all__ = ["APP_NAME", "APP_TAGLINE", "__version__", "create_app"]

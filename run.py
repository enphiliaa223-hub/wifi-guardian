#!/usr/bin/env python3
"""Titik masuk aplikasi WiFi Guardian.

- ``python3 run.py --check`` menjalankan pemeriksaan dasar tanpa server.
- ``python3 run.py`` menjalankan server Flask hanya di alamat loopback yang
  dikonfigurasi (bawaan http://127.0.0.1:5000).
"""

from __future__ import annotations

import argparse

from app import __version__
from app.core.selfcheck import run_selfcheck


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wifi-guardian",
        description="WiFi Guardian — Advanced Network Security Lab",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="jalankan pemeriksaan dasar tanpa menjalankan server",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.check:
        return run_selfcheck()

    from app import create_app

    app = create_app()
    config = app.config["APP_CONFIG"]
    print(f"WiFi Guardian {__version__} berjalan di http://{config.host}:{config.port}")
    print("Tekan Ctrl+C untuk menghentikan server.")
    app.run(
        host=config.host,
        port=config.port,
        debug=False,
        use_reloader=False,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

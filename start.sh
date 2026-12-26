#!/usr/bin/env bash
# WiFi Guardian — peluncur aplikasi lokal.
#
# Aplikasi hanya mendengarkan di 127.0.0.1:5000. Skrip ini tidak memasang
# paket, tidak meminta sudo, dan tidak mengubah konfigurasi sistem.

set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
    echo "[GAGAL] Python 3 tidak ditemukan." >&2
    exit 1
fi

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
    cat <<'EOF'
Penggunaan:
  ./start.sh --check   Jalankan pemeriksaan dasar tanpa server
  ./start.sh           Jalankan server lokal di http://127.0.0.1:5000

Anda juga dapat memeriksa dependensi terlebih dahulu dengan:
  ./install.sh --check
EOF
    exit 0
fi

cd "$ROOT_DIR"
exec "$PYTHON_BIN" "$ROOT_DIR/run.py" "$@"

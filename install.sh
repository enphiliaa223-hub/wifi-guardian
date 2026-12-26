#!/usr/bin/env bash
# WiFi Guardian — skrip instalasi yang aman.
#
# Bawaan: HANYA memeriksa dependensi dan struktur proyek. Tidak memasang
# apa pun dan tidak mengubah sistem.
#
# Opsional: ./install.sh --install-deps
#   Meminta konfirmasi interaktif sebelum memasang paket sistem melalui apt.
#   Pemasangan hanya dilakukan jika pengguna mengetik PASANG.

set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"
INSTALL_DEPS=0

usage() {
    cat <<'EOF'
Penggunaan:
  ./install.sh                 Periksa dependensi dan struktur proyek (bawaan, aman)
  ./install.sh --check         Sama dengan pemeriksaan bawaan
  ./install.sh --install-deps  Tawarkan pemasangan paket yang belum ada via apt
  ./install.sh --help          Tampilkan bantuan ini

Skrip ini tidak pernah menjalankan apt, pip, atau sudo kecuali Anda memilih
--install-deps dan mengetik konfirmasi PASANG pada terminal interaktif.
EOF
}

case "${1:-}" in
    ""|--check|--verify)
        ;;
    --install-deps)
        INSTALL_DEPS=1
        ;;
    -h|--help)
        usage
        exit 0
        ;;
    *)
        echo "Pilihan tidak dikenal: $1" >&2
        usage >&2
        exit 2
        ;;
esac

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
    echo "[GAGAL] Python 3 tidak ditemukan. Pasang Python 3 terlebih dahulu." >&2
    exit 1
fi

echo "WiFi Guardian — Pemeriksaan Instalasi"
echo "Direktori proyek : $ROOT_DIR"
echo "Python           : $("$PYTHON_BIN" --version 2>&1)"
echo

# Mendeteksi modul Python yang belum tersedia. Tidak ada impor berat di sini.
MISSING="$("$PYTHON_BIN" - <<'PY'
import importlib.util

modules = ("flask", "scapy", "cryptography", "weasyprint", "pytest")
print(" ".join(name for name in modules if importlib.util.find_spec(name) is None))
PY
)"

if [[ -z "$MISSING" ]]; then
    echo "[OK] Semua dependensi Python tersedia: flask, scapy, cryptography, weasyprint, pytest."
    echo
    exec "$PYTHON_BIN" "$ROOT_DIR/run.py" --check
fi

echo "[PERINGATAN] Modul Python belum tersedia: $MISSING"
echo

if [[ "$INSTALL_DEPS" -ne 1 ]]; then
    cat <<'EOF'
Tidak ada paket yang dipasang. Untuk memasang dependensi yang kurang,
jalankan secara manual:

    ./install.sh --install-deps

Skrip tersebut akan meminta konfirmasi sebelum menjalankan apt.
EOF
    exit 1
fi

if [[ ! -t 0 ]]; then
    echo "[GAGAL] Mode --install-deps memerlukan terminal interaktif untuk konfirmasi." >&2
    exit 2
fi

for required_cmd in apt-get sudo; do
    if ! command -v "$required_cmd" >/dev/null 2>&1; then
        echo "[GAGAL] Perintah '$required_cmd' tidak tersedia. Pasang dependensi secara manual." >&2
        exit 1
    fi
done

declare -A APT_PACKAGE=(
    [flask]="python3-flask"
    [scapy]="python3-scapy"
    [cryptography]="python3-cryptography"
    [weasyprint]="python3-weasyprint"
    [pytest]="python3-pytest"
)

APT_PACKAGES=()
for module_name in $MISSING; do
    APT_PACKAGES+=("${APT_PACKAGE[$module_name]}")
done

echo "Paket sistem yang akan dipasang melalui apt:"
printf '  - %s\n' "${APT_PACKAGES[@]}"
echo
echo "Tindakan ini memerlukan hak administrator (sudo) dan mengubah sistem Anda."
read -r -p "Ketik PASANG untuk melanjutkan, atau tekan Enter untuk batal: " JAWABAN

if [[ "$JAWABAN" != "PASANG" ]]; then
    echo "Dibatalkan. Tidak ada paket yang dipasang."
    exit 1
fi

sudo apt-get update
sudo apt-get install -y "${APT_PACKAGES[@]}"

echo
echo "Pemasangan selesai. Menjalankan pemeriksaan ulang..."
exec "$PYTHON_BIN" "$ROOT_DIR/run.py" --check

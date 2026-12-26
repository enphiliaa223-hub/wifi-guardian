# Troubleshooting WiFi Guardian

## 1. Aplikasi tidak bisa dijalankan
**Gejala:** `./start.sh` gagal atau error Python.

**Cek:**
```bash
python3 --version
./install.sh --check
./start.sh --check
```

**Solusi:**
- Pastikan Python 3.10+ tersedia.
- Pastikan dependensi terpasang (`Flask`, `scapy`, `cryptography`, `WeasyPrint`, `pytest`).
- Jalankan dari root proyek: `/home/enphilia/project_linux`.

## 2. Port 5000 sedang digunakan
**Gejala:** error bind port.

**Cek:**
```bash
ss -ltnp | grep :5000
```

**Solusi:**
- Hentikan proses yang memakai port 5000 (jika aman).
- Atau jalankan dengan port lain via env:
  ```bash
  WIFI_GUARDIAN_PORT=5001 ./start.sh
  ```
- Aplikasi tetap harus bind ke localhost.

## 3. Database gagal dibuat
**Gejala:** error SQLite / permission denied.

**Cek:**
- Direktori `data/` ada dan bisa ditulis.
- Jalankan:
  ```bash
  ./start.sh --check
  ```

**Solusi:**
- Pastikan permission direktori proyek/data benar.
- Jangan arahkan `WIFI_GUARDIAN_DATA_DIR` ke lokasi yang tidak bisa ditulis.
- Jangan hapus `data/` saat aplikasi sedang berjalan.

## 4. PDF gagal dibuat dan fallback HTML
**Gejala:** laporan dibuat tapi formatnya HTML, bukan PDF.

**Penyebab umum:**
- WeasyPrint terpasang tetapi dependensi sistem rendering PDF tidak lengkap.

**Solusi:**
- Gunakan laporan HTML (fallback aman sudah otomatis).
- Cek instalasi WeasyPrint/dependensi sistem sesuai OS Anda.
- Tetap bisa unduh dan baca laporan HTML.

## 5. Browser tidak bisa membuka localhost
**Gejala:** halaman tidak terbuka.

**Cek:**
- Pastikan server berjalan dan log menunjukkan `http://127.0.0.1:5000`.
- Coba:
  ```bash
  curl http://127.0.0.1:5000/api/health
  ```

**Solusi:**
- Buka URL yang benar: `http://127.0.0.1:5000`.
- Jangan gunakan `0.0.0.0` untuk diakses sebagai bind publik (aplikasi memang dibatasi localhost).
- Jika memakai VM/port forwarding, pastikan forwarding mengarah ke localhost VM dengan benar.

## 6. Tidak tersedia Wi-Fi adapter di VirtualBox
**Gejala:** Wi-Fi adapter tidak terdeteksi.

**Penjelasan:**
- Ini normal pada VM/mesin tanpa adapter Wi-Fi.
- WiFi Guardian akan menampilkan status “tidak ada adaptor Wi-Fi”.

**Yang masih bisa dilakukan:**
- Inspeksi interface kabel/virtual (mis. `eth0`, `lo`).
- Monitoring pasif neighbor table.
- Semua lab simulasi, crypto, PCAP offline, audit, laporan, learning.

## 7. Monitoring tidak menampilkan perangkat
**Cek:**
- Pastikan Mode B aktif.
- Pastikan scope subnet sudah diotorisasi.
- Klik “Jalankan Refresh Pasif”.

**Catatan:**
- Inventaris pasif hanya melihat neighbor table lokal (bukan scan). Jika belum ada lalu lintas/neighbor, hasil bisa sedikit.

## 8. CSRF error saat POST API
**Gejala:** `csrf_failed`.

**Solusi:**
- Ambil token via `GET /api/session`.
- Kirim header `X-CSRF-Token`.
- Pastikan Origin sesuai host lokal aplikasi.

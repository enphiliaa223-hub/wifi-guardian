<div align="center">

**Bahasa Indonesia** | [English](README.en.md)

![WiFi Guardian banner](assets/banner.svg)

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white) ![Flask](https://img.shields.io/badge/Flask-000000?style=for-the-badge&logo=flask&logoColor=white) ![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white) ![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=white) ![HTML](https://img.shields.io/badge/HTML-E34F26?style=for-the-badge&logo=html5&logoColor=white) ![CSS](https://img.shields.io/badge/CSS-1572B6?style=for-the-badge&logo=css3&logoColor=white) ![Chart.js](https://img.shields.io/badge/Chart.js-FF6384?style=for-the-badge) ![Scapy](https://img.shields.io/badge/Scapy-1E88E5?style=for-the-badge) ![Cryptography](https://img.shields.io/badge/Cryptography-6D28D9?style=for-the-badge) ![pytest](https://img.shields.io/badge/pytest-0A9EDC?style=for-the-badge)

</div>

## Tentang Proyek

**WiFi Guardian** adalah aplikasi web lokal (Flask, Python, SQLite) untuk belajar keamanan jaringan dan Wi-Fi dari sisi pertahanan. Aplikasi berjalan hanya di loopback `127.0.0.1:5000` dan menyediakan tiga mode keselamatan: **A — Edukasi**, **B — Pertahanan Jaringan Rumah** (inspeksi pasif), dan **C — Simulasi Terisolasi** (lab sintetis). Fitur utamanya mencakup inventaris perangkat pasif dari neighbor table, monitoring perubahan dan topologi, lab Evil Twin/MITM/Fake Login/Public Wi-Fi, kuis keamanan, lab kriptografi & analisis PCAP offline, Security Auditor dengan skor transparan, laporan HTML/PDF, serta Learning Path. Aplikasi ini **bukan** alat hacking atau audit jaringan orang lain; seluruh simulasi memakai data sintetis/dummy.

## Dokumentasi Lain

- [Dokumentasi proyek](docs/README.md) — panduan pengguna, dokumentasi teknis, troubleshooting, keamanan.
- [README proyek asli](README-PROYEK.md) — penjelasan lengkap fitur, instalasi, batas keamanan, dan daftar dokumentasi.
- [Dokumentasi teknis](docs/DOKUMENTASI_TEKNIS.md) — arsitektur, endpoint API, dan database.

## Fitur Utama

- Tiga mode keselamatan: A Edukasi, B Pertahanan Jaringan Rumah, C Simulasi Terisolasi.
- Inspeksi jaringan lokal pasif (IP/subnet/gateway/DNS/interface) dan inventaris perangkat dari neighbor table — tanpa scanning atau packet capture.
- Monitoring perubahan perangkat/gateway/DNS/interface/koneksi dan topologi dari data inventaris aktual.
- Lab simulasi sintetis: Evil Twin Simulator, MITM Simulator, Fake Login Awareness, Public Wi-Fi Lab, dan Security Quiz.
- Lab kriptografi (enkripsi/dekripsi demo, SHA-256, tanda tangan digital) dan analisis PCAP offline dari `samples/`.
- Security Auditor internal dengan Security Score transparan, laporan HTML/PDF (fallback HTML), serta Learning Path berbasis progres.
- Antarmuka Bahasa Indonesia dengan aset lokal tanpa CDN (Chart.js 4.1.1 disertakan di `app/static/vendor/`).
- 15 modul tes pytest untuk API, database, frontend, keamanan, dan audit laporan.

## Teknologi & Bahasa yang Digunakan

| Bahasa / Teknologi | Peran |
|---|---|
| Python 3 + Flask | Backend API dan web |
| SQLite | Database lokal (dibuat saat runtime di `data/`) |
| Jinja2 + CSS + JavaScript modular | Frontend lokal tanpa CDN |
| Chart.js 4.1.1 (vendor lokal) | Grafik dashboard dan statistik |
| Scapy | Parsing PCAP offline dari `samples/` |
| cryptography | Lab enkripsi, hash, dan tanda tangan digital |
| WeasyPrint (opsional) | Ekspor PDF dengan fallback HTML |
| pytest + compileall | Pengujian otomatis dan pemeriksaan sintaks |

## Pratinjau

![Pratinjau WiFi Guardian](assets/preview.svg)

## Struktur Proyek

```text
wifi-guardian/
├── app/                  # Flask app: core, routes, services, templates, static
│   ├── core/             # config, modes, safety guard, security, validators
│   ├── routes/           # web + API blueprints (system, network, labs, crypto, reports, ...)
│   ├── services/         # devices, events, labs, network, crypto/PCAP, auditor, reports
│   ├── static/           # CSS, JS modular, favicon, Chart.js lokal (vendor)
│   └── templates/        # dashboard, devices, events, labs, crypto, network, reports, settings, learning
├── data/                 # runtime (DB SQLite, uploads, reports) — isi runtime tidak di-commit
├── docs/                 # panduan pengguna, teknis, troubleshooting, keamanan, arsitektur Rust
├── samples/              # synthetic_lab.pcap + README
├── tests/                # 15 modul pytest + conftest
├── install.sh            # cek/install dependensi (opsional)
├── start.sh              # cek & jalankan server lokal
├── run.py                # entrypoint Flask
├── requirements.txt
├── README-PROYEK.md      # README asli proyek (dipertahankan)
└── README.md / README.en.md
```

## Menjalankan Secara Lokal

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./start.sh --check
./start.sh
# buka http://127.0.0.1:5000
python3 -m compileall -q app run.py tests
python3 -m pytest -q
```

## Keamanan & Konfigurasi

Aplikasi hanya untuk edukasi dan berjalan lokal di `127.0.0.1`; tidak melakukan scanning aktif, packet capture, deauth, ARP spoofing, atau serangan nyata. Database runtime `data/wifi_guardian.db`, cache Python, dan `.pytest_cache` tidak disertakan. Tidak ada API key atau kredensial di repositori; secret Flask default dibuat acak per proses dan bisa diatur lewat `WIFI_GUARDIAN_SECRET_KEY`. Repositori bersifat **PRIVATE**.

## Download

- **Source code (zip / tar.gz):** buka tab [Releases](https://github.com/enphiliaa223-hub/wifi-guardian/releases) → pilih rilis terbaru → unduh **Source code (zip)** atau **Source code (tar.gz)**.
- **Clone repositori (perlu akses akun GitHub yang diizinkan karena repo PRIVATE):**
  ```bash
  git clone https://github.com/enphiliaa223-hub/wifi-guardian.git
  ```
- **Arsip rilis:** setiap rilis menyediakan berkas zip siap unduh sebagai lampiran.

## Metadata

| Keterangan | Detail |
|---|---|
| Dibuat | 24 Desember 2026 (perkiraan dari metadata file) |
| Snapshot backup | 27 Desember 2026 |
| Pembuat | Muhammad Reinaldi ([@enphiliaa223-hub](https://github.com/enphiliaa223-hub)) |
| Status | Proyek edukasi / aplikasi lokal (Tahap 10 — finalisasi) |
| Visibilitas | Private |
| Lisensi | Belum ditentukan — hubungi pembuat sebelum menggunakan |

---

<div align="center"><sub>Dibuat oleh Muhammad Reinaldi · 27 Desember 2026</sub></div>

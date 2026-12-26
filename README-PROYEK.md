# WiFi Guardian — Advanced Network Security Lab

WiFi Guardian adalah aplikasi laboratorium edukasi keamanan jaringan/Wi-Fi yang berjalan **lokal** di Linux. Aplikasi ini membantu pengguna memahami konsep keamanan jaringan, memantau kondisi jaringan lokal secara **pasif**, mempelajari simulasi serangan secara **aman/sintetis**, dan menghasilkan laporan audit internal.

> **Status:** Tahap 10 (Finalisasi) — Tahap 1–9 selesai dan lolos pengujian lokal.
>
> **Penting:** WiFi Guardian **bukan** alat hacking, **bukan** alat audit jaringan orang lain, dan **bukan** sertifikasi keamanan.

## Tujuan
- Edukasi keamanan jaringan/Wi-Fi dengan antarmuka Bahasa Indonesia.
- Inspeksi jaringan lokal secara pasif (tanpa scanning/paket capture).
- Simulasi kesadaran serangan menggunakan data sintetis.
- Lab kriptografi (enkripsi/hash/tanda tangan digital) dengan data dummy.
- Analisis PCAP contoh secara offline.
- Audit internal, skor transparan, laporan, dan jalur belajar.

## Fitur Utama

### Mode keselamatan (A/B/C)
- **Mode A — Edukasi**: materi, kuis, dan tampilan aman tanpa akses inspeksi jaringan.
- **Mode B — Pertahanan Jaringan Rumah**: inspeksi jaringan lokal pasif, inventaris perangkat pasif/manual, monitoring perubahan, audit/laporan.
- **Mode C — Simulasi Terisolasi**: lab kesadaran serangan dan crypto/PCAP (data sintetis/dummy). Tidak ada serangan nyata.

### Jaringan (pasif)
- Inspeksi IP/subnet/gateway/DNS/interface lokal.
- Deteksi status koneksi dan ketiadaan adaptor Wi-Fi.
- Inventaris perangkat dari neighbor table secara pasif (Mode B).
- Monitoring perubahan perangkat baru/hilang, gateway, DNS, interface, koneksi.
- Topologi jaringan dari data inventaris aktual.
- Penjelasan edukatif pada informasi jaringan.

### Lab simulasi (aman/sintetis)
- Evil Twin Simulator (perbandingan AP asli vs tiruan, indikator, keputusan pengguna, alur).
- MITM Simulator (diagram, HTTP vs HTTPS, plaintext vs ciphertext dummy, TLS/sertifikat).
- Fake Login Awareness (portal fiktif, input dummy tidak dikirim/disimpan).
- Public Wi-Fi Lab (risiko hotspot, HTTPS/VPN, checklist).
- Security Quiz (penilaian server + penjelasan).

### Crypto & PCAP offline
- Enkripsi/dekripsi demo (data dummy).
- Hash SHA-256 (efek perubahan 1 karakter).
- Tanda tangan digital (verifikasi valid/tidak valid).
- Analisis PCAP contoh offline dari `samples/` (metadata saja).

### Audit, laporan, learning
- Security Auditor internal (konfigurasi app lokal, CSRF/cookie/trusted host/localhost binding, file penting, PCAP sintetis, DB).
- Security Score transparan (bobot aturan, status, alasan, rekomendasi).
- Report Generator HTML/PDF (fallback HTML bila PDF gagal) + unduh/hapus.
- Learning Path berbasis progres/kuis/audit.

## Teknologi
- **Backend:** Python 3, Flask
- **Database:** SQLite (lokal)
- **Frontend:** HTML/CSS/JavaScript (tanpa CDN, aset lokal)
- **Chart:** Chart.js lokal (`app/static/vendor/chart.js`)
- **Kriptografi:** `cryptography`
- **PCAP parsing offline:** Scapy (`rdpcap`) untuk file contoh lokal
- **PDF:** WeasyPrint (opsional saat runtime; fallback HTML)
- **Testing:** pytest, compileall, Selenium smoke test (opsional)

## Arsitektur Singkat
- Browser (UI lokal) ↔ Flask API lokal (`127.0.0.1:5000`) ↔ Service layer ↔ SQLite.
- Aset frontend disajikan lokal oleh Flask.
- Data jaringan diambil dari status lokal/neighbor table secara pasif (bukan scan).
- Simulasi lab/crypto/PCAP menggunakan data sintetis/dummy/offline.

## Struktur Direktori (ringkas)
```text
project_linux/
├── app/                    # aplikasi Flask, service, route, template, static
├── data/                   # SQLite, uploads, reports (runtime lokal)
├── docs/                   # dokumentasi
├── samples/                # PCAP contoh/sintetis offline
├── tests/                  # automated tests
├── install.sh              # cek/install dependensi (opsional)
├── start.sh                # cek/jalankan server lokal
├── run.py                  # entrypoint
└── README.md
```

## Persyaratan Sistem
- Linux (dikembangkan/dicek di Kali Linux; Python 3.10+).
- Python 3 dan dependensi dari `requirements.txt` (`Flask`, `scapy`, `cryptography`, `WeasyPrint`, `pytest`).
- Browser modern untuk membuka UI lokal.
- Opsional: Chromium + chromedriver untuk smoke test Selenium.

## Instalasi
1. Masuk ke direktori proyek:
   ```bash
   cd /home/enphilia/project_linux
   ```
2. Cek dependensi (tanpa memasang paket sistem):
   ```bash
   ./install.sh --check
   ```
3. (Opsional, butuh persetujuan/akses sesuai sistem Anda) pasang dependensi:
   ```bash
   ./install.sh --install-deps
   ```
   > Skrip ini tidak dijalankan otomatis oleh aplikasi. Jangan gunakan sudo jika tidak diizinkan.

## Menjalankan Aplikasi
1. Jalankan pemeriksaan dasar:
   ```bash
   ./start.sh --check
   ```
2. Jalankan server lokal:
   ```bash
   ./start.sh
   ```
3. Buka browser ke:
   - `http://127.0.0.1:5000`

Server hanya bind ke loopback (`127.0.0.1`).

## Menghentikan Aplikasi dengan Aman
- Di terminal tempat `./start.sh` berjalan, tekan `Ctrl + C`.
- Tunggu proses Flask berhenti.
- Jangan menghapus folder `data/` jika ingin menyimpan riwayat event, progres belajar, dan laporan.

## Pengujian
```bash
python3 -m compileall -q app run.py tests
python3 -m pytest -q
./start.sh --check
```

## Batas Keamanan (ringkas)
- Tidak ada pemindaian jaringan aktif/otomatis.
- Tidak ada packet capture langsung.
- Tidak ada ARP spoofing, deauth, rogue AP, atau intersepsi jaringan nyata.
- Tidak ada credential harvesting / pengambilan password/token/cookie/data pribadi.
- Tidak ada perubahan konfigurasi sistem/jaringan.
- Tidak ada akses jaringan eksternal oleh fitur aplikasi.
- Simulasi lab/crypto/PCAP menggunakan data sintetis/dummy/offline.
- Security Score adalah audit internal transparan, **bukan sertifikasi keamanan**.

## Dokumentasi
- [Index Dokumentasi](docs/README.md)
- [Panduan Pengguna](docs/PANDUAN_PENGGUNA.md)
- [Dokumentasi Teknis](docs/DOKUMENTASI_TEKNIS.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Dokumentasi Keamanan](docs/KEAMANAN.md)

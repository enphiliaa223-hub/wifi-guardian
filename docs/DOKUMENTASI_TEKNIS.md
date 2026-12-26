# Dokumentasi Teknis WiFi Guardian

## 1. Arsitektur
- **Frontend:** template Jinja2 + CSS lokal + JavaScript modular (`app/static/js/*.js`).
- **Backend:** Flask app factory (`app/__init__.py`) + blueprint route API/web.
- **Service layer:** logika domain (`app/services/*.py`).
- **Database:** SQLite (`data/wifi_guardian.db`) via `app/db.py` + `app/schema.sql`.
- **Keamanan:** mode guard (`SafetyGuard`), CSRF token session, header keamanan, validasi input, localhost binding.

Alur umum:
1. Browser memuat halaman dari route web.
2. JS memanggil API `/api/...`.
3. API memvalidasi input/mode/CSRF.
4. Service membaca/menulis SQLite atau membaca status lokal pasif.
5. API mengembalikan JSON `{data: ...}` atau `{data, meta}` / `{error: ...}`.

## 2. Struktur Direktori
```text
app/
  __init__.py              # create_app, config Flask, register blueprint
  db.py                    # koneksi SQLite, init schema
  schema.sql               # schema tabel
  core/                    # config, mode/safety, security, validators, errors
  routes/                  # web + API blueprints
  services/                # logic: devices, events, learning, network, labs, crypto, audit, reports
  templates/               # halaman HTML
  static/
    css/app.css
    js/*.js
    img/favicon.svg
    vendor/chart.js/
data/                      # runtime (db, uploads, reports)
samples/                   # PCAP contoh/sintetis
docs/                      # dokumentasi
tests/                     # pytest
```

## 3. Konfigurasi
Konfigurasi utama (`app/core/config.py` / env):
- `WIFI_GUARDIAN_HOST` (default `127.0.0.1`, hanya loopback diterima)
- `WIFI_GUARDIAN_PORT` (default `5000`)
- `WIFI_GUARDIAN_BASE_DIR`
- `WIFI_GUARDIAN_DATA_DIR` (default `<base>/data`)
- `WIFI_GUARDIAN_MONITOR_INTERVAL_SECONDS` (tersimpan; monitoring refresh dijalankan pasif/manual via API)
- `WIFI_GUARDIAN_SECRET_KEY` (opsional; bila kosong app membuat secret acak per proses)

Runtime dirs: `data/`, `data/uploads/`, `data/reports/`.

## 4. Endpoint API (ringkas)

### Sistem / Mode / Scope (`/api`)
- `GET /api/health` — status app/db/mode.
- `GET /api/session` — CSRF token + session info.
- `GET /api/modes` — daftar mode.
- `GET /api/mode` — mode aktif + permission.
- `POST /api/mode` — ganti mode (CSRF, konfirmasi untuk B/C).
- `GET /api/settings` — settings publik.
- `GET /api/network/scope` — status scope subnet.
- `PUT /api/network/scope` — simpan scope subnet terotorisasi (Mode B, CSRF).
- `DELETE /api/network/scope` — cabut scope (Mode B, CSRF).

### Devices (`/api/devices`, Mode B)
- `GET /api/devices`
- `POST /api/devices`
- `GET /api/devices/<id>`
- `PATCH /api/devices/<id>`
- `DELETE /api/devices/<id>`

### Events (`/api/events`)
- `GET /api/events`
- `GET /api/events/<id>`
- `POST /api/events/<id>/acknowledge` (CSRF)

### Network inspection/monitor (`/api/network`, Mode B)
- `GET /api/network/inspection` — inspeksi pasif.
- `GET /api/network/monitor/status` — status snapshot monitoring.
- `POST /api/network/monitor/refresh` — refresh pasif (sync neighbor + deteksi perubahan + events).

### Learning (`/api/learning`)
- `GET /api/learning/progress`
- `PUT /api/learning/progress/<lesson_key>` (CSRF)
- `DELETE /api/learning/progress/<lesson_key>` (CSRF)
- `GET /api/learning/quiz-results`
- `POST /api/learning/quiz-results` (CSRF)
- `GET /api/learning/path` — rekomendasi jalur belajar.

### Labs (`/api/labs`, Mode C)
- `GET /api/labs/evil-twin`
- `GET /api/labs/mitm`
- `GET /api/labs/fake-login`
- `GET /api/labs/public-wifi`
- `GET /api/labs/quiz`
- `POST /api/labs/quiz/grade` (CSRF)

### Crypto/PCAP (`/api/crypto`, Mode C)
- `POST /api/crypto/encrypt` (CSRF)
- `POST /api/crypto/hash` (CSRF)
- `POST /api/crypto/signature` (CSRF)
- `GET /api/crypto/pcap/samples`
- `POST /api/crypto/pcap/analyze` (CSRF, file dari `samples/` saja)

### Reports (`/api/reports`)
- `GET /api/reports`
- `GET /api/reports/<id>`
- `GET /api/reports/latest-audit`
- `POST /api/reports/generate` (Mode B, CSRF)
- `GET /api/reports/<id>/download`
- `DELETE /api/reports/<id>` (Mode B, CSRF)

## 5. Database (SQLite)
Tabel utama (`app/schema.sql`):
- `settings` — mode/scope/monitoring flags.
- `devices` — inventaris perangkat.
- `security_events` — event keamanan lokal.
- `reports` — metadata laporan.
- `learning_progress` — progres materi.
- `quiz_results` — hasil kuis.
- `network_snapshots` — snapshot monitoring pasif.

Catatan:
- Query menggunakan parameter SQLite (bukan string SQL mentah dari input user).
- Data sensitif (password/token/cookie/isi pesan pribadi) tidak disimpan.

## 6. Alur Penting

### Mode & SafetyGuard
- `SafetyGuard` memutuskan izin aksi (inspect/monitor/lab/active discovery/router/sudo).
- Router admin dan operasi privileged selalu ditolak.
- Active discovery dibatasi subnet privat + konfirmasi + mode B.

### Monitoring pasif
- Baca interface/route/DNS/neighbors lokal.
- Sinkronkan kandidat perangkat dalam cakupan lokal.
- Bandingkan snapshot sebelumnya.
- Catat event perubahan ke DB.

### Report audit
- Auditor mengumpulkan cek internal.
- Hitung skor transparan berbobot.
- Render HTML; coba PDF via WeasyPrint; fallback HTML jika gagal.
- Simpan file di `data/reports/` dan metadata di DB.

## 7. Frontend
- Halaman: dashboard, devices, network, events, learning, labs, crypto, reports, settings.
- JS memakai namespace `WG` (`app/static/js/app.js`) untuk API wrapper, CSRF, toast, mode, chart.
- Chart.js lokal, tanpa CDN.
- Tidak ada script inline (CSP friendly).

## 8. Testing
- `tests/` mencakup unit/integrasi API, DB, safety, frontend structure, network inspector, labs, crypto, report/audit.
- Perintah:
  - `python3 -m compileall -q app run.py tests`
  - `python3 -m pytest -q`
  - `./start.sh --check`

# Arsitektur Rust WiFi Guardian (Rencana)

## 1. Target Arsitektur
Aplikasi desktop lokal berbasis **Tauri 2**:
- **Frontend**: HTML/CSS/JS lokal (reuse dari Python, adaptasi pemanggilan API).
- **Backend**: Rust (Tauri commands + services + SQLite).
- **Distribusi**: Windows desktop executable/bundle; source ZIP; GitHub repo.

Tidak ada server web publik. Tidak ada cloud dependency.

## 2. Struktur Workspace yang Diusulkan

```text
wifi-guardian-rust/
├── ui/                          # frontend (reuse/adaptasi dari app/templates+static)
│   ├── index.html               # dashboard
│   ├── devices.html ...
│   ├── css/app.css
│   ├── js/app.js
│   ├── js/*.js
│   ├── img/favicon.svg
│   └── vendor/chart.js/chart.umd.js
├── src-tauri/
│   ├── Cargo.toml
│   ├── tauri.conf.json
│   ├── capabilities/            # izin Tauri (allowlist command minimum)
│   ├── migrations/              # SQL migrasi
│   └── src/
│       ├── main.rs              # entry desktop
│       ├── lib.rs               # tauri builder / command registration
│       ├── app_state.rs         # AppState (db pool/path/config)
│       ├── error.rs             # AppError -> JSON error contract
│       ├── commands/            # Tauri commands (pengganti Flask routes)
│       │   ├── mod.rs
│       │   ├── dispatch.rs      # adapter sementara (allowlist ketat)
│       │   ├── system.rs
│       │   ├── devices.rs
│       │   ├── events.rs
│       │   ├── network.rs
│       │   ├── learning.rs
│       │   ├── labs.rs
│       │   ├── crypto.rs
│       │   └── reports.rs
│       ├── core/
│       │   ├── mod.rs
│       │   ├── config.rs
│       │   ├── constants.rs
│       │   ├── modes.rs         # SafetyGuard + Mode A/B/C
│       │   ├── validators.rs    # subnet/IP/path validation
│       │   ├── time.rs
│       │   └── security.rs      # kebijakan desktop-safe (path/file allowlist)
│       ├── db/
│       │   ├── mod.rs
│       │   ├── connection.rs
│       │   └── migrations.rs
│       ├── models/              # struct DTO/DB rows
│       │   ├── mod.rs
│       │   ├── device.rs
│       │   ├── event.rs
│       │   ├── report.rs
│       │   ├── learning.rs
│       │   └── network.rs
│       └── services/
│           ├── mod.rs
│           ├── settings_service.rs
│           ├── mode_service.rs
│           ├── event_service.rs
│           ├── device_service.rs
│           ├── network_inspector.rs
│           ├── learning_service.rs
│           ├── lab_service.rs
│           ├── crypto_pcap_service.rs
│           ├── security_auditor.rs
│           └── report_generator.rs
├── docs/                        # docs migrasi/teknis
├── samples/                     # PCAP sintetis
├── tests/                       # integration tests (Rust)
└── README.md
```

## 3. Layering

```text
UI (JS) -> Tauri invoke(command, payload)
        -> commands/* (validasi input + mode guard + allowlist)
        -> services/* (business logic)
        -> db/* / OS read-only adapters
        -> SQLite / local files (samples,reports)
```

Aturan:
- `commands` tidak berisi SQL kompleks; hanya parse/validate/authorize + panggil service.
- `services` berisi business logic dan transaksi DB.
- `core` berisi aturan murni (mode, validator, constants).
- `db` berisi koneksi/migrasi/query helper.
- Frontend **tidak** mendapat akses shell/filesystem bebas.

## 4. Keputusan `api_dispatch` (Evaluasi)

### 4.1 Evaluasi
`api_dispatch(method,path,query,body)` membantu paritas cepat karena frontend Python saat ini memakai `fetch('/api/...')`. Namun dispatcher generik berisiko menjadi pintu backend tak terbatas bila menerima path/method sembarang.

### 4.2 Keputusan
- **Boleh dipakai sementara** hanya sebagai adapter kompatibilitas.
- **Wajib allowlist route + HTTP method** eksplisit.
- Request yang tidak cocok allowlist ditolak (`404/405` equivalen) tanpa memanggil service.
- **Tidak boleh** ada fallback dinamis yang memetakan string ke fungsi backend bebas.
- **Target akhir:** command Tauri bertipe dan spesifik per domain.

### 4.3 Allowlist dispatcher (minimum)
Contoh bentuk allowlist (konsep):
- `GET /api/health`
- `GET /api/session`
- `GET|POST /api/mode` ...
- `GET|POST|PATCH|DELETE /api/devices...` (dengan pola ID numerik)
- `GET|POST /api/reports/generate` dst.

Aturan allowlist:
- Method harus cocok.
- Path harus cocok pola literal/regex ketat.
- Parameter path (ID) divalidasi numerik/slug sebelum dispatch.
- Body/query divalidasi oleh handler domain.

### 4.4 Kontrak response
Pertahankan shape Python:
- sukses: `{ "data": ... }` atau `{ "data": ..., "meta": ... }`
- error: `{ "error": { "code": "...", "message": "...", "fields": { ... } } }`

## 5. State Aplikasi
`AppState` (managed Tauri state):
- `db_pool` / connection manager SQLite.
- `app_config` (base_dir, data_dir, reports_dir, samples_dir).
- `app_version`.
- tidak menyimpan secret sensitif di frontend.

## 6. DB dan Migrasi
- SQLite file di direktori data aplikasi desktop (Tauri app data dir) atau path yang dikonfigurasi.
- Pengujian migrasi memakai **salinan DB**; DB Python asli tidak dimodifikasi.
- Sebelum migrasi: backup unik, non-overwrite.
- Migrasi transaksional dan dapat dipulihkan dari backup saat gagal.
- Schema aktual divalidasi sebelum penetapan versi.

## 7. Network Inspector (Cross-platform)

Abstraksi trait:

```rust
trait NetworkInspector {
  fn inspect(&self) -> Result<InspectionSnapshot>;
  fn neighbors(&self) -> Result<Vec<NeighborEntry>>;
}
```

### 7.1 Linux
- Baca `/proc`, `/sys/class/net`, dan command read-only `ip -j ...` (argumen tetap) seperti Python.

### 7.2 Windows (rancangan khusus)
Prioritas: **API sistem yang stabil** untuk adapter/IP/gateway/DNS/neighbors.
- Prioritas 1: Windows API / crate yang membungkus GetAdaptersAddresses/GetIpForwardTable/GetBestRoute/ARP table (read-only).
- Prioritas 2 (fallback read-only): perintah OS dengan executable dan argumen tetap, tanpa shell interpolation.
  - Contoh kandidat: `ipconfig /all`, `arp -a`, `netsh interface ip show ...` (dipilih saat implementasi berdasarkan stabilitas output).

Aturan Windows:
- Semua operasi read-only.
- Tanpa shell interpolation (`cmd /C` string bebas dilarang).
- Tidak ada scanning alternatif (tidak ping sweep, tidak nmap, tidak arp scan).
- Jika data tidak tersedia/gagal parse: tampilkan status `tidak tersedia` + alasan aman.

## 8. Report & File Safety
- Path laporan hanya dari nama file yang lolos validasi regex + resolve dalam `reports_dir`.
- Tolak path traversal dan symlink escape (canonical path harus tetap di dalam base dir).
- Download/export lewat command Tauri yang mengembalikan bytes/path yang diizinkan.
- Hapus laporan hanya menghapus file di `reports_dir`.
- Akses filesystem dibatasi ke `data/`, `data/reports/`, `samples/`; tidak ada akses shell/filesystem bebas untuk frontend.

## 9. Frontend Reuse
- Salin template menjadi halaman HTML statis.
- Pertahankan CSS/JS/Chart.js lokal.
- Ganti pemanggilan `fetch` ke adapter Tauri.
- Pertahankan ID DOM agar logic JS minim perubahan.
- Frontend tidak diberi permission shell/filesystem bebas.
- Tidak ada koneksi jaringan eksternal; semua aset lokal.

## 10. Observability/Logging
- Log lokal aplikasi (level info/warn/error) tanpa data sensitif.
- Error user-facing tetap Bahasa Indonesia.

## 11. Build Targets
- Dev: Linux/Windows desktop.
- Release utama: Windows x64 (`.exe` bundle via Tauri).
- Artefak tambahan: ZIP source (exclude `target/`, `node_modules/` bila ada, DB runtime).

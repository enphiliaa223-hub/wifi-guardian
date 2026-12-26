# Rencana Migrasi WiFi Guardian (Python -> Rust/Tauri)

## 1. Tujuan
Dokumen ini merencanakan rewrite penuh WiFi Guardian dari Python/Flask menjadi aplikasi desktop Rust berbasis Tauri 2, dengan target akhir:
- Aplikasi Windows Desktop (`.exe` / bundle installer Tauri sesuai kebutuhan distribusi Windows).
- ZIP source code.
- GitHub repository.

Dokumen ini adalah **tahap perencanaan (11A/11A.1)**. Tidak ada rewrite kode, instalasi dependency, perubahan DB, atau perubahan konfigurasi sistem pada tahap ini.

## 2. Ruang Lingkup Audit (Tahap 1–10 Python)

### 2.1 Yang sudah ada (referensi)
- Backend Flask lokal (`127.0.0.1:5000`) + SQLite + frontend HTML/CSS/JS lokal.
- Mode keselamatan A/B/C dengan konfirmasi frasa.
- Inspeksi jaringan pasif (interface/IP/subnet/gateway/DNS/Wi-Fi status) dan monitoring pasif (neighbor table + deteksi perubahan).
- Inventaris perangkat manual/pasif.
- Event keamanan lokal.
- Lab serangan sintetis (Evil Twin, MITM, Fake Login Awareness, Public Wi-Fi, Quiz).
- Crypto lab dummy (enkripsi, SHA-256, tanda tangan digital) + analisis PCAP offline dari `samples/`.
- Security auditor internal + skor transparan + report generator HTML/PDF + download.
- Learning progress/quiz + learning path rekomendasi.
- Dashboard terintegrasi.
- 418 pytest lulus + selfcheck 13/13.

### 2.2 Batas keamanan yang wajib dipertahankan
- Tidak ada packet capture langsung.
- Tidak ada ARP spoofing, deauth, rogue AP, MITM nyata, intersepsi jaringan nyata.
- Tidak ada pemindaian jaringan aktif/otomatis.
- Tidak ada credential harvesting/password/token/cookie/isi pesan pribadi.
- Tidak ada akses jaringan eksternal oleh fitur aplikasi.
- Tidak ada perubahan konfigurasi sistem/jaringan.
- Tidak ada operasi privileged/sudo.
- Tidak ada shell command generik yang diekspos ke frontend.
- Security Score bukan sertifikasi keamanan.

## 3. Strategi Migrasi

### Fase 0 — Persiapan (sekarang)
- Audit Python (selesai di dokumen ini).
- Bekukan perilaku referensi Python.
- Siapkan struktur repo Rust baru di folder terpisah (mis. `rust/` atau repo baru) tanpa menghapus Python.

### Fase 1 — Fondasi Rust/Tauri
- Buat workspace Rust + app Tauri 2.
- Definisikan command Tauri bertipe/spesifik; adapter `api_dispatch` hanya sementara dengan allowlist method+route ketat.
- Implementasi config, error model, DB layer, migrasi schema.
- Port SafetyGuard/mode/validators.

### Fase 2 — Domain Services
- Port services: settings, mode, events, devices, learning, reports, audit, lab, crypto, network inspector.
- Pertahankan kontrak data JSON yang sudah dipakai frontend sebisa mungkin.

### Fase 3 — Frontend adaptasi
- Reuse aset frontend (HTML/CSS/JS) dengan adaptasi lapisan komunikasi:
  - Opsi A (disarankan): adapter JS `fetch('/api/...')` -> `invoke(...)` dengan peta command eksplisit.
  - Opsi sementara: `api_dispatch` hanya untuk paritas awal, dibatasi allowlist route + HTTP method.
- Frontend tidak boleh mendapat akses shell atau filesystem bebas.
- Pertahankan bahasa Indonesia dan layout Light Technical Ledger.

### Fase 4 — Paritas fitur & testing
- Test unit Rust + integration test command/service.
- Uji manual UI desktop.
- Uji migrasi DB menggunakan **salinan database** (DB Python asli tidak dimodifikasi).
- Uji build Windows.

### Fase 5 — Distribusi
- Build Windows `.exe` (Tauri bundle).
- Buat ZIP source (tanpa artefak build/DB sensitif).
- Siapkan repo GitHub (README, LICENSE, CI opsional lokal, release notes).

## 4. Prinsip Rewrite
- **Paritas dulu, optimasi kemudian.**
- **Python tetap utuh** sampai Rust lulus uji paritas.
- **DB kompatibel**: Rust harus bisa membaca DB Python lama dengan migrasi aman.
- **DB asli aman**: pengujian migrasi memakai salinan; DB Python asli tidak dimodifikasi.
- **Kontrak API stabil**: field JSON dipertahankan untuk meminimalkan rewrite frontend.
- **Keamanan lebih ketat di desktop**: tidak ada server publik, command Tauri allowlist sempit, tidak ada shell/filesystem bebas untuk frontend.

## 5. Pemetaan Komponen Python -> Rust

| Python | Rust (target) |
|---|---|
| `app/__init__.py` (Flask factory) | `src-tauri/src/app.rs` / bootstrap Tauri |
| `app/db.py` + `schema.sql` | `src-tauri/src/db/mod.rs` + migrations SQL |
| `app/core/*` | `src-tauri/src/core/*` |
| `app/services/*` | `src-tauri/src/services/*` |
| `app/routes/api_*.py` | `src-tauri/src/commands/*.rs` (Tauri commands bertipe) |
| `app/routes/web.py` | tidak diperlukan; Tauri serve frontend statis |
| `app/templates/static` | `ui/` (frontend asset) |
| pytest | `cargo test` + test integration Rust |

## 6. Keputusan Arsitektur Tauri (`api_dispatch`)

- `api_dispatch` **dievaluasi**: berguna untuk paritas awal, tetapi berisiko bila generik.
- Jika digunakan sementara: **wajib allowlist route + HTTP method** eksplisit, validasi parameter path, dan penolakan default untuk request non-allowlist.
- **Dilarang** dispatcher generik yang dapat memanggil fungsi backend sembarang berdasarkan string bebas.
- **Target akhir:** command Tauri bertipe dan spesifik per domain (`mode_get`, `devices_list`, `reports_generate`, dst.).
- Frontend tidak boleh memperoleh akses shell atau filesystem bebas; hanya command yang diizinkan.

## 7. Rancangan Kompatibilitas Windows (Network Inspector)

- Buat implementasi `NetworkInspector` khusus Windows (read-only).
- Prioritas 1: API sistem Windows yang stabil untuk adapter/IP/gateway/DNS/neighbor.
- Prioritas 2: command OS read-only dengan executable dan argumen tetap, tanpa shell interpolation.
- Semua operasi read-only; tidak ada perubahan konfigurasi.
- Jika gagal: tampilkan status "tidak tersedia" dengan alasan aman.
- **Tidak ada** scanning alternatif (tanpa ping sweep, tanpa nmap, tanpa arp scan, tanpa capture).

## 8. Strategi Migrasi Database (Aman)

- Migrasi diuji pada **salinan** database; DB Python asli tidak dimodifikasi.
- Validasi schema aktual (`sqlite_master`, `PRAGMA table_info`, foreign keys, migration table) sebelum menetapkan versi.
- Backup sebelum migrasi: nama unik timestamp, **tidak menimpa backup lama**.
- Migrasi transaksional; jika gagal, rollback/pulihkan dari backup.
- Pengujian wajib: row count, foreign key check, ID, settings, reports, learning progress (sebelum/sesudah sama).
- Detail: lihat `docs/DATABASE_MIGRATION.md`.

## 9. Keamanan Desktop (Ringkas)

- Tauri capabilities/permission minimum; hanya command yang didaftarkan.
- Filesystem dibatasi ke direktori aplikasi yang diperlukan (`data/`, `data/reports/`, `samples/`).
- Tolak path traversal dan symlink escape.
- Tidak ada koneksi jaringan eksternal oleh fitur aplikasi.
- Tidak ada shell command generik; OS command (jika ada) fixed executable + fixed args.
- Pertahankan seluruh batas keamanan WiFi Guardian.
- Detail: lihat `docs/RUST_SECURITY_DESIGN.md`.

## 10. Risiko dan Mitigasi

| Risiko | Dampak | Mitigasi |
|---|---|---|
| Perbedaan perilaku API | UI rusak | Pertahankan shape JSON; test kontrak; allowlist dispatch |
| Migrasi DB merusak data | kehilangan riwayat | salinan DB untuk tes, backup unik non-overwrite, transaksi, validasi schema aktual, rollback |
| Fitur OS-specific (neighbor/route) | hasil beda di Windows | abstraksi `NetworkInspector` per OS; API Windows prioritas; fallback read-only fixed-arg; status tidak tersedia |
| PDF generation di Windows | report gagal | fallback HTML (sudah ada di Python) |
| CSP/asset path Tauri | UI tidak load | konfigurasi asset Tauri ketat + test smoke |
| Scope creep rewrite | proyek lama rusak | folder/repo terpisah, Python jangan dihapus |

## 11. Kriteria Selesai Migrasi (nanti)
- Semua fitur Python utama punya padanan Rust.
- DB Python lama dapat dibuka oleh Rust tanpa kehilangan data (terbukti dengan uji salinan).
- UI berbahasa Indonesia berjalan di desktop Windows.
- Test Rust lulus; smoke test UI lulus.
- Checklist paritas fitur lulus (lihat `docs/FEATURE_MAPPING.md`).
- Tidak ada kemampuan berbahaya yang ditambahkan.
- Python lama tetap ada sebagai referensi sampai sign-off.

## 12. Deliverable Tahap 11A (dokumen)
- `docs/MIGRATION_PLAN.md` (ini)
- `docs/RUST_ARCHITECTURE.md`
- `docs/FEATURE_MAPPING.md`
- `docs/DATABASE_MIGRATION.md`
- `docs/RUST_SECURITY_DESIGN.md`

## 13. Yang Tidak Dilakukan di Tahap 11A
- Tidak membuat kode Rust/Tauri.
- Tidak mengubah kode Python.
- Tidak mengubah `data/wifi_guardian.db`.
- Tidak install dependency.
- Tidak menjalankan sudo.
- Tidak membuat installer.

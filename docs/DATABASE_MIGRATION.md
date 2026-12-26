# Rencana Migrasi Database SQLite (Python -> Rust)

## 1. Tujuan
Memastikan aplikasi Rust/Tauri dapat memakai database WiFi Guardian Python yang sudah ada **tanpa merusak data**.

Prinsip:
- Python DB adalah sumber data existing.
- Database Python asli **tidak boleh dimodifikasi selama pengujian migrasi**.
- Pengujian migrasi selalu menggunakan **salinan database**.
- Migrasi Rust harus idempotent, bertahap, transaksional, dan dapat dipulihkan jika gagal.

## 2. Kondisi Database Python Saat Ini

### File
- Default Python: `data/wifi_guardian.db`
- Runtime juga memakai `data/uploads/` dan `data/reports/`.

### Tabel (baseline schema aktual Python)
- `schema_migrations(version, applied_at)`
- `settings(key, value, updated_at)`
- `devices(...)`
- `security_events(...)`
- `reports(...)`
- `learning_progress(...)`
- `quiz_results(...)`
- `network_snapshots(snapshot_key, snapshot_json, captured_at, updated_at)`

### Default settings (harus tetap ada)
- `current_mode = A`
- `mode_confirmed_at = ""`
- `authorized_home_subnet = ""`
- `authorized_at = ""`
- `discovery_confirmed_at = ""`
- `monitoring_enabled = "0"`

## 3. Kebijakan Pengujian & Backup (Wajib)

### 3.1 Salinan untuk pengujian
- Setiap pengujian migrasi memakai salinan file DB (contoh: copy ke direktori kerja tes sementara).
- DB Python asli (`data/wifi_guardian.db`) hanya dibaca untuk pembuatan salinan; **tidak ditulis**.
- Laporan hasil/artefak tes disimpan terpisah dari DB asli.

### 3.2 Backup sebelum migrasi runtime
- Sebelum migrasi pada file target, buat backup dengan nama unik timestamp:
  - `wifi_guardian.db.bak.YYYYMMDD-HHMMSS`
- Jika nama sudah ada, tambahkan suffix tambahan (mis. counter/UUID pendek); **backup lama tidak boleh ditimpa**.
- Backup dibuat sebagai copy file utuh; verifikasi ukuran/keberadaan backup sebelum migrasi.
- DB asli Python tidak dipakai sebagai file target migrasi in-place saat pengujian.

### 3.3 Transaksional & pemulihan
- Migrasi data/DDL yang memungkinkan dijalankan dalam transaksi SQLite.
- Jika ada langkah yang tidak dapat digabung (jarang), catat urutan dan siapkan rollback berbasis backup.
- Jika migrasi gagal:
  1. rollback transaksi (bila aktif),
  2. tutup koneksi,
  3. pulihkan dari backup/copy yang diketahui baik,
  4. laporkan error tanpa menghapus backup.

## 4. Validasi Schema Aktual Sebelum Menetapkan Versi

Sebelum menetapkan "v1/v2" pada implementasi Rust, lakukan validasi schema aktual:
- Baca `sqlite_master` untuk tabel/index.
- Baca `PRAGMA table_info(<table>)` untuk kolom.
- Baca `PRAGMA foreign_key_list(<table>)`.
- Baca `PRAGMA user_version` dan isi `schema_migrations` (jika ada).
- Bandingkan dengan baseline Python `app/schema.sql`.

Aturan:
- **Jangan mengasumsikan versi hanya dari angka**; schema aktual adalah sumber kebenaran.
- Jika schema cocok baseline Python: tandai kompatibel baseline v1.
- Jika schema lebih lama/parsial: terapkan migrasi additive sampai kompatibel.
- Jika schema lebih baru/tidak dikenal: hentikan migrasi otomatis, minta review (no destructive action).

## 5. Strategi Migrasi

### 5.1 Alur
1. **Detect**: file DB ada/tidak.
2. **Copy test/runtime-safe**: operasi migrasi pada copy/target yang diizinkan.
3. **Backup**: buat backup unik (tidak menimpa).
4. **Open**: `PRAGMA foreign_keys=ON; busy_timeout`.
5. **Validate schema aktual**.
6. **Apply baseline schema**: `CREATE TABLE IF NOT EXISTS ...` (kompatibel Python).
7. **Apply additive migrations** yang dibutuhkan (hanya naik level aman).
8. **Seed settings default**: `INSERT OR IGNORE`.
9. **Post-migration validation**.
10. **Commit** hanya jika semua validasi lulus.

### 5.2 Kompatibilitas mundur
- Tidak rename/drop kolom existing pada fase awal.
- Hanya migrasi additive:
  - tabel baru,
  - index baru,
  - kolom baru nullable/default (jika diperlukan).
- Jika butuh restrukturisasi besar: buat tabel baru + copy data + transaksi + verifikasi + swap terkontrol.

## 6. Rencana Versi Schema Rust

| Versi | Aksi | Catatan |
|---:|---|---|
| 1 | Baseline Python-compatible | menerima DB Python apa adanya setelah validasi schema aktual |
| 2 (usulan) | Tambah metadata migrasi app (`app_source`, `migrated_from`) opsional | additive, tidak wajib |
| 3 (usulan) | Index tambahan sesuai kebutuhan performa | additive |

> Versi 2+ belum dieksekusi sekarang; hanya rencana. Penetapan versi implementasi wajib lewat validasi schema aktual.

## 7. Pemetaan Tabel ke Struct Rust

| Tabel | Struct Rust (usulan) |
|---|---|
| `settings` | `SettingRow { key, value, updated_at }` / map |
| `devices` | `DeviceRow` |
| `security_events` | `SecurityEventRow` (`metadata_json` -> `serde_json::Value`) |
| `reports` | `ReportRow` |
| `learning_progress` | `LearningProgressRow` |
| `quiz_results` | `QuizResultRow` |
| `network_snapshots` | `NetworkSnapshotRow` |

Tipe waktu: ISO 8601 UTC string (kompatibel Python).

## 8. Validasi Pasca Migrasi (Wajib)

Checklist:
- Tabel wajib ada.
- `PRAGMA foreign_key_check` kosong.
- `PRAGMA integrity_check` = `ok`.
- `settings` berisi semua key default.
- Row count sebelum/sesudah migrasi sama untuk tabel existing.
- ID existing (`devices`, `security_events`, `reports`, `learning_progress`, `quiz_results`) tetap utuh.
- Relasi `security_events.related_device_id` masih valid/NULL sesuai data.
- Reports metadata tetap terbaca (termasuk `file_name`, `overall_score`, `status`).
- Learning progress & quiz results tetap terbaca.
- Aplikasi bisa membaca mode/scope/progress/reports lama.

## 9. Pengujian Migrasi yang Harus Dibuat Saat Implementasi

### 9.1 Kasus uji
- DB Python kosong/inisialisasi baru.
- DB Python berisi data dummy Tahap 1–8 (devices/events/reports/learning/quiz).
- DB lama tanpa `network_snapshots`.
- DB dengan event metadata JSON invalid.
- Idempotent: jalankan migrasi dua kali.
- Simulasi gagal di tengah migrasi (harus pulih dari backup/copy).

### 9.2 Assertion wajib
- **Row count** sama sebelum/sesudah untuk semua tabel existing.
- **Foreign key**: `PRAGMA foreign_key_check` kosong.
- **ID**: semua ID lama masih ada dan tidak berubah.
- **Settings**: semua key default ada; nilai existing tidak hilang.
- **Reports**: metadata/count/ID/file_name tetap.
- **Learning progress**: count/ID/lesson_key/status tetap.
- **Quiz results**: count/ID/score/passed tetap.

### 9.3 Bukti uji
- Simpan log hasil uji (pass/fail + count) di artefak tes, bukan di DB asli.
- Jangan modifikasi `data/wifi_guardian.db` asli saat pengujian.

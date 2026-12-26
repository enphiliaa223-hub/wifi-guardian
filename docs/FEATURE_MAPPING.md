# Pemetaan Fitur Python -> Rust (WiFi Guardian)

## 1. Ringkasan Modul

| Modul Python | Fungsi | Target Rust |
|---|---|---|
| `app/core/config.py` | config loopback/dirs/limits | `core/config.rs` |
| `app/core/constants.py` | konstanta domain | `core/constants.rs` |
| `app/core/modes.py` | Mode A/B/C + SafetyGuard | `core/modes.rs` |
| `app/core/validators.py` | validasi CIDR/target IP | `core/validators.rs` |
| `app/core/security.py` | CSRF/session/header policy (web) | `core/security.rs` (desktop-safe policy) |
| `app/core/errors.py` | error JSON | `error.rs` |
| `app/core/input_validation.py` | validasi input | `commands/*` + helper validasi |
| `app/services/mode_service.py` | switch mode, scope auth/revoke | `services/mode_service.rs` |
| `app/services/device_service.py` | CRUD device | `services/device_service.rs` |
| `app/services/event_service.py` | event list/ack/insert | `services/event_service.rs` |
| `app/services/network_inspector.py` | inspeksi pasif + monitor snapshot | `services/network_inspector.rs` |
| `app/services/learning_service.py` | progress/quiz/learning path | `services/learning_service.rs` |
| `app/services/lab_service.py` | skenario sintetis + grading quiz | `services/lab_service.rs` |
| `app/services/crypto_pcap_service.py` | crypto demo + PCAP offline | `services/crypto_pcap_service.rs` |
| `app/services/security_auditor.py` | audit internal + score | `services/security_auditor.rs` |
| `app/services/report_generator.py` | HTML/PDF report + file path | `services/report_generator.rs` |
| `app/services/report_service.py` | metadata report | `services/report_service.rs` |

## 2. Pemetaan Halaman UI

| Halaman Python | File | Fitur | Target Rust |
|---|---|---|---|
| Dashboard | `templates/dashboard.html` + `js/dashboard.js` | ringkasan mode/event/device/learning/report, chart, audit summary, network summary | `ui/dashboard.html` + reuse JS |
| Perangkat | `devices.html` + `devices.js` | CRUD perangkat (Mode B) | reuse |
| Topologi & Cakupan | `network.html` + `network.js` + `topology.js` | scope, inspeksi pasif, monitoring refresh, topologi | reuse |
| Peristiwa | `events.html` + `events.js` | list/filter/detail/ack event | reuse |
| Pembelajaran | `learning.html` + `learning.js` | progress, quiz results, learning path | reuse |
| Lab Serangan | `labs.html` + `labs.js` | 5 modul simulasi sintetis | reuse |
| Crypto & PCAP | `crypto.html` + `crypto.js` | enkripsi/hash/signature/PCAP offline | reuse |
| Laporan | `reports.html` + `reports.js` | generate/download/delete report | reuse |
| Pengaturan | `settings.html` + `settings.js` | mode/scope/security info | reuse |

## 3. Pemetaan Endpoint/API -> Tauri Command

| HTTP Python | Perilaku | Command Rust (usulan) |
|---|---|---|
| `GET /api/health` | health app/db/mode | `system_health` |
| `GET /api/session` | CSRF token/session | `system_session` (atau stub kompatibilitas desktop) |
| `GET /api/modes` | daftar mode | `mode_list` |
| `GET /api/mode` | mode aktif+permission | `mode_get` |
| `POST /api/mode` | switch mode | `mode_set` |
| `GET /api/settings` | public settings | `settings_get` |
| `GET/PUT/DELETE /api/network/scope` | scope subnet | `scope_get/authorize/revoke` |
| `GET/POST/PATCH/DELETE /api/devices*` | CRUD device | `devices_list/create/get/update/delete` |
| `GET/POST /api/events*` | list/get/ack | `events_list/get/ack` |
| `GET /api/network/inspection` | inspeksi pasif | `network_inspection_get` |
| `GET /api/network/monitor/status` | status snapshot | `network_monitor_status` |
| `POST /api/network/monitor/refresh` | refresh pasif | `network_monitor_refresh` |
| `GET/PUT/DELETE /api/learning/progress*` | progress | `learning_progress_*` |
| `GET/POST /api/learning/quiz-results` | quiz result | `quiz_results_list/create` |
| `GET /api/learning/path` | learning path | `learning_path_get` |
| `GET /api/labs/*` + `POST quiz/grade` | data sintetis lab | `labs_*` |
| `POST /api/crypto/*` + `GET pcap/samples` | crypto/pcap offline | `crypto_*` |
| `GET/POST /api/reports*` | list/get/generate/download/delete | `reports_*` |

Catatan: untuk paritas cepat, dapat dibuat command `api_dispatch(method,path,query,body)` yang memanggil handler internal.

## 4. Aturan Bisnis yang Harus Sama

### Mode
- A: edukasi saja.
- B: inspeksi/monitoring jaringan lokal terotorisasi; butuh konfirmasi `SAYA MENGERTI`.
- C: lab simulasi terisolasi; butuh konfirmasi `SIMULASI TERISOLASI`.
- Pindah keluar/masuk Mode B mereset scope/monitoring context (dan snapshot monitoring).

### Scope/Subnet
- Hanya IPv4 privat RFC1918.
- CIDR strict (bit host harus 0).
- Maks 256 alamat.
- Otorisasi scope butuh Mode B + konfirmasi eksplisit.
- Tidak ada scanning saat otorisasi.

### Device
- Create/update/delete hanya Mode B.
- Minimal MAC atau IP.
- MAC dinormalisasi uppercase colon.
- Konflik key (mac/ip) ditolak.

### Monitoring pasif
- Sumber: local interface/route/DNS + neighbor table read-only.
- Tidak ada ping sweep/capture/spoof.
- Sync device pasif hanya dalam scope lokal yang diizinkan.
- Catat event perubahan gateway/DNS/interface/connection/device.

### Labs/Crypto
- Mode C saja.
- Semua data sintetis/dummy.
- Fake login tidak menerima/menyimpan kredensial.
- PCAP hanya dari `samples/`, metadata saja, tanpa payload pesan pribadi.

### Reports
- Generate hanya Mode B.
- HTML/PDF (fallback HTML jika PDF gagal).
- Skor transparan; disclaimer non-sertifikasi.
- Download/delete aman terhadap path traversal.

## 5. Pemetaan Event/DB

Event types tetap:
`mode_changed, network_scope_authorized, network_scope_revoked, device_appeared, device_disappeared, device_updated, device_removed, interface_changed, gateway_changed, dns_changed, connection_lost, connection_restored, security_warning, report_generated`.

Severity: `info, warning, critical`.

## 6. Pemetaan Testing

| Python (saat ini) | Rust (target) |
|---|---|
| pytest unit service | `cargo test` unit |
| pytest API integration | integration test command handlers |
| frontend structure tests | UI smoke/e2e test desktop (script) |
| selfcheck script | `wg selfcheck` command (opsional) |

## 7. Gap yang Perlu Keputusan Saat Implementasi
- Windows network inspector implementation detail (prioritas API Windows; fallback command read-only fixed-arg).
- PDF engine di Windows (crate Rust) dengan fallback HTML.
- `api_dispatch` hanya sementara: wajib allowlist method+path; target akhir command typed spesifik.

## 8. Checklist Pengujian Paritas (Terpisah per Fitur)

Setiap fitur harus lulus semua kriteria sebelum dianggap paritas.

### 8.1 Dashboard
- [ ] Dashboard memuat tanpa error.
- [ ] Kartu statistik menampilkan data nyata dari backend.
- [ ] Grafik severity/aktivitas tampil atau empty state benar.
- [ ] Ringkasan audit terbaru tampil (atau "belum ada audit").
- [ ] Ringkasan jaringan tampil sesuai mode.
- Kriteria lulus: angka/status sesuai API; tidak ada error console; mode A menampilkan state terkunci untuk data Mode B.

### 8.2 Mode A/B/C
- [ ] Default mode A.
- [ ] Ganti ke B butuh konfirmasi persis `SAYA MENGERTI`.
- [ ] Ganti ke C butuh konfirmasi persis `SIMULASI TERISOLASI`.
- [ ] Akses fitur dibatasi sesuai mode.
- [ ] Pindah keluar/masuk Mode B mereset scope/monitoring context.
- Kriteria lulus: semua guard sesuai matriks SafetyGuard; tidak ada bypass via command/API.

### 8.3 Network Inspector dan Monitoring Pasif
- [ ] Inspeksi menampilkan IP/subnet/gateway/DNS/interface/status koneksi.
- [ ] Kasus tanpa Wi-Fi adapter menampilkan status "tidak tersedia" dengan aman.
- [ ] Refresh monitoring pasif mencatat event perubahan.
- [ ] Tidak ada scanning/ping sweep/capture.
- [ ] Di Windows: inspector memakai API sistem prioritas; fallback command read-only fixed-arg tanpa shell interpolation.
- Kriteria lulus: output read-only; perubahan gateway/DNS/interface/connection/perangkat tercatat; gagal baca OS menampilkan status tidak tersedia tanpa mencoba scanning alternatif; tidak ada koneksi jaringan eksternal.

### 8.4 Device Inventory
- [ ] List/create/update/delete device di Mode B.
- [ ] Mode A/C menolak mutasi.
- [ ] Validasi MAC/IP/field.
- Kriteria lulus: CRUD benar, data tersimpan di DB, error validasi jelas.

### 8.5 Security Events
- [ ] List/filter event.
- [ ] Detail event tampil.
- [ ] Acknowledge event bekerja.
- Kriteria lulus: event dari mode/scope/device/monitor/report muncul; acknowledge idempotent.

### 8.6 Lima Modul Attack Awareness
- [ ] Evil Twin menampilkan perbandingan AP asli/tiruan, indikator, alur, keputusan.
- [ ] MITM menampilkan diagram HTTP vs HTTPS, plaintext/ciphertext dummy, TLS/sertifikat.
- [ ] Fake Login fiktif; input dummy tidak dikirim/disimpan.
- [ ] Public Wi-Fi menampilkan skenario/risiko/HTTPS/VPN/checklist.
- [ ] Quiz menilai otomatis dan menampilkan penjelasan.
- Kriteria lulus: semua hanya Mode C; data sintetis; tidak ada kredensial nyata; tidak ada aksi jaringan nyata.

### 8.7 Enkripsi, SHA-256, RSA-PSS
- [ ] Enkripsi demo: plaintext->ciphertext->decrypt kembali.
- [ ] SHA-256: hash berubah saat input berubah 1 karakter.
- [ ] RSA-PSS: verifikasi valid untuk pesan asli, gagal untuk pesan diubah.
- Kriteria lulus: hasil kriptografi benar; data dummy saja.

### 8.8 Offline PCAP
- [ ] Daftar sample hanya dari `samples/`.
- [ ] Analisis hanya file .pcap/.pcapng di `samples/`.
- [ ] Output metadata saja (tanpa payload pesan pribadi).
- [ ] Path traversal ditolak.
- Kriteria lulus: analisis offline berhasil; file di luar samples tidak bisa dibaca.

### 8.9 Security Auditor
- [ ] Audit memeriksa localhost, cookie/session policy, CSRF policy, trusted host, file penting, PCAP, DB.
- [ ] Skor transparan dan disclaimer non-sertifikasi tampil.
- Kriteria lulus: tidak ada scan jaringan; rekomendasi aman; hasil konsisten.

### 8.10 HTML/PDF Reports
- [ ] Generate report (Mode B) membuat metadata DB + file.
- [ ] PDF dicoba; fallback HTML bila gagal.
- [ ] Download aman (path allowlist).
- [ ] Delete menghapus metadata dan file terkait di `data/reports/`.
- Kriteria lulus: file hanya di reports dir; unduh/hapus menolak path traversal dan symlink escape; tidak ada akses jaringan eksternal.

### 8.11 Learning Path dan Quiz
- [ ] Progress CRUD bekerja.
- [ ] Quiz result tersimpan dan skor benar.
- [ ] Learning path menampilkan rekomendasi berbasis progres/kuis/audit.
- Kriteria lulus: data persisten di DB; rekomendasi tampil.

### 8.12 Settings dan Database
- [ ] Settings tampil sesuai mode/scope.
- [ ] DB dibuka tanpa merusak data lama.
- [ ] Migrasi diuji pada salinan DB; DB Python asli tidak dimodifikasi.
- [ ] Backup unik (tidak menimpa backup lama); migrasi transaksional dan dapat dipulihkan.
- Kriteria lulus: row count/foreign key/ID/settings/reports/learning progress sama sebelum-sesudah migrasi pada copy; validasi schema aktual dilakukan sebelum penetapan versi.

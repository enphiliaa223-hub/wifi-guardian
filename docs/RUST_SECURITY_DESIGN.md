# Rancangan Keamanan Rust/Tauri WiFi Guardian

## 1. Tujuan Keamanan
Menjaga WiFi Guardian tetap lokal, aman, dan edukatif saat dipindah ke desktop Rust/Tauri.

## 2. Model Ancaman (desktop)
Ancaman utama:
- Path traversal / symlink escape saat baca/unduh/hapus laporan atau sample.
- Command injection jika memanggil command OS.
- Frontend webview memanggil command Tauri yang terlalu luas (dispatcher generik).
- Eskalasi fitur menjadi scanning/capture/intersepsi nyata.
- Kebocoran data sensitif lewat log/error/UI.
- Migrasi DB merusak data atau menimpa backup lama.
- Koneksi jaringan eksternal yang tidak diperlukan.

## 3. Batas Fitur (Tidak Boleh Ada)
- Tidak ada packet capture langsung.
- Tidak ada deauth, rogue AP, ARP spoofing, MITM nyata.
- Tidak ada pemindaian aktif/otomatis (tidak ping sweep, tidak nmap, tidak arp scan).
- Tidak ada credential harvesting / penyimpanan password/token/cookie/isi pesan pribadi.
- Tidak ada akses jaringan eksternal oleh fitur aplikasi.
- Tidak ada sudo/privileged operation.
- Tidak ada perubahan konfigurasi sistem/jaringan.
- Tidak ada shell command generik.
- Security Score bukan sertifikasi keamanan.

## 4. Keamanan Tauri

### 4.1 Allowlist command (wajib)
- Hanya command WiFi Guardian yang didaftarkan di Tauri builder.
- Tidak expose command shell generic.
- Target akhir: command bertipe dan spesifik per domain.
- Jika `api_dispatch` dipakai sementara:
  - wajib allowlist route + HTTP method eksplisit,
  - validasi parameter path (mis. ID numerik),
  - tolak default untuk route/method yang tidak terdaftar,
  - **dilarang** mapping string bebas ke fungsi backend.

### 4.2 Capabilities / permissions minimum
- Prinsip least privilege.
- Izinkan hanya capability yang dibutuhkan command aplikasi.
- Filesystem: batasi ke direktori aplikasi yang diperlukan saja:
  - `data/` (DB/runtime app data),
  - `data/reports/` (metadata/file laporan),
  - `samples/` (PCAP sintetis read-only untuk analisis).
- Tidak memberi akses filesystem luas (home/root arbitrary) ke frontend.
- Tidak ada permission shell plugin/sidecar generic.
- Tidak ada permission jaringan keluar untuk fitur aplikasi (default: tidak ada).
- Tidak ada plugin yang tidak dipakai.
- Webview devtools dinonaktifkan untuk release.

### 4.3 Webview / CSP
- Aset lokal saja.
- CSP ketat: `default-src 'self'`; script lokal; style lokal (+ inline hanya jika diperlukan dan diaudit).
- Tidak ada remote CDN/script.
- `connect-src` tidak mengarah ke endpoint eksternal.

## 5. Validasi Input
- Semua payload command divalidasi di Rust (tipe, panjang, format, enum allowlist).
- Mode/permission dicek sebelum aksi sensitif.
- Subnet/IP divalidasi dengan parser ketat (RFC1918, CIDR strict, max host).
- Nama file PCAP/report divalidasi regex + basename only + ekstensi yang diizinkan.
- Query/path/body yang tidak sesuai skema ditolak dengan error aman.

## 6. Keamanan File (Path Traversal / Symlink Escape)
- Semua operasi file memakai base directory yang diizinkan.
- Tolak input path absolut, `..`, separator path, NUL byte, dan nama tersembunyi tidak sah.
- Resolve path canonical lalu verifikasi masih berada di dalam base directory yang diizinkan.
- Tolak symlink escape: jika target resolve keluar base dir, tolak.
- Report download: hanya file dalam `reports_dir`.
- Report delete: hanya file dalam `reports_dir`, termasuk sidecar `.json` terkait yang lolos validasi.
- PCAP analyze: hanya `samples/` dan ekstensi `.pcap/.pcapng`.
- DB backup/migrasi: hanya di direktori data aplikasi yang diizinkan.

## 7. Keamanan OS Command (Jika Dipakai)

Network inspector mungkin butuh read-only OS command (tergantung OS).

### 7.1 Aturan umum
- Tanpa shell interpolation.
- Tidak memanggil shell generik (`sh -c`, `cmd /C`, PowerShell script string bebas dilarang).
- Executable dan argumen tetap (hardcoded allowlist).
- Tidak menerima argumen command dari user/frontend.
- Timeout singkat.
- Parse output sebagai data, bukan eksekusi.
- Jika gagal/timeout/parse error: tampilkan status "tidak tersedia" dengan alasan aman.
- **Tidak ada** fallback ke scanning alternatif.

### 7.2 Windows
- Prioritas 1: API sistem Windows yang stabil (read-only).
- Prioritas 2: command read-only fixed-arg (contoh kandidat: `ipconfig /all`, `arp -a`, `netsh ...` yang dipilih saat implementasi).
- Semua operasi read-only, tanpa perubahan konfigurasi sistem.

### 7.3 Linux
- Read-only (`ip -j ...`, baca `/proc`/`/sys`) dengan argumen tetap.

## 8. Keamanan Data & Database
- DB SQLite lokal dengan foreign keys ON.
- Parameterized queries (`rusqlite` params), tanpa string SQL dari user.
- Tidak menyimpan password/token/cookie/isi pesan pribadi.
- Event metadata JSON dibatasi ukuran.
- Log tidak memuat data sensitif.

### 8.1 Migrasi DB aman
- Migrasi diuji pada **salinan** DB; DB Python asli tidak dimodifikasi saat pengujian.
- Validasi schema aktual sebelum menetapkan versi migrasi.
- Backup file DB sebelum migrasi runtime dengan nama unik timestamp; **backup lama tidak ditimpa**.
- Migrasi transaksional; gagal => rollback/pulihkan dari backup.
- Uji row count, foreign key, ID, settings, reports, learning progress.

## 9. Error Handling
- Error internal tidak membocorkan path sensitif/stack trace ke UI.
- UI menerima error Bahasa Indonesia dengan kode stabil.
- Panic dihindari pada jalur input user.

## 10. Keamanan Build/Distribusi
- Release build dengan profil Rust release.
- Jangan bundle `data/` runtime user ke installer/ZIP.
- ZIP source exclude: `target/`, DB lokal, laporan user, file sementara.
- Repo GitHub: jangan commit DB, reports runtime, secrets.
- Tambah `.gitignore` untuk artefak build dan data runtime.

## 11. Pengujian Keamanan (saat implementasi)
- Unit test: validator subnet/IP/path, mode guard, allowlist dispatch.
- Integration test: mode guard command, path traversal, symlink escape, reject non-allowlist route/method.
- Test DB migration: salinan DB, backup non-overwrite, transaksional, rollback/pulih, row count/foreign key/ID/settings/reports/learning progress.
- Test network inspector: gagal command/API => status tidak tersedia, tanpa scanning alternatif.
- Test UI smoke tanpa command berbahaya.
- Static review: cari command shell bebas, SQL string concat, path join unsafe, permission/capability berlebih.

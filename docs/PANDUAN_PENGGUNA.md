# Panduan Pengguna WiFi Guardian

## 1. Menjalankan Aplikasi
```bash
cd /home/enphilia/project_linux
./start.sh --check
./start.sh
```
Buka `http://127.0.0.1:5000`.

Untuk berhenti: tekan `Ctrl + C` di terminal yang menjalankan server.

## 2. Mode A/B/C

### Mode A — Edukasi
- Untuk belajar tanpa inspeksi jaringan.
- Fitur jaringan Mode B (devices/monitoring) terkunci.
- Lab serangan dan Crypto/PCAP (Mode C) terkunci.

### Mode B — Pertahanan Jaringan Rumah
- Untuk inspeksi pasif jaringan lokal Anda sendiri.
- Aktifkan dengan konfirmasi teks: `SAYA MENGERTI`.
- Bisa mengotorisasi subnet rumah privat (RFC1918) secara eksplisit.
- Bisa menjalankan refresh monitoring pasif dan membuat laporan audit.

### Mode C — Simulasi Terisolasi
- Untuk lab serangan dan crypto/PCAP dengan data sintetis/dummy.
- Aktifkan dengan konfirmasi teks: `SIMULASI TERISOLASI`.
- Tidak melakukan serangan/intersepsi jaringan nyata.

> Catatan: berpindah mode bisa mereset konteks monitoring/scope sesuai desain aman.

## 3. Halaman Dashboard
- Ringkasan mode, statistik event, progres belajar, jumlah laporan.
- Grafik komposisi event dan aktivitas 7 hari.
- Ringkasan inspeksi jaringan (Mode B).
- Ringkasan audit terbaru (skor, temuan warn/fail, rekomendasi utama).
- Tombol ubah mode.

## 4. Halaman Perangkat (Mode B)
- Menampilkan inventaris perangkat.
- Tambah/edit/hapus perangkat manual (Mode B).
- Perangkat pasif dapat muncul dari sinkronisasi neighbor table pasif saat monitoring refresh.
- Jika bukan Mode B, halaman menampilkan state terkunci.

## 5. Halaman Topologi & Cakupan Jaringan
- Otorisasi subnet rumah privat (contoh format: `192.168.1.0/24`).
- Inspeksi pasif: IP/subnet, gateway, DNS, interface, status koneksi, adaptor Wi-Fi.
- Refresh Monitoring Pasif: membaca neighbor table lokal dan mencatat perubahan.
- Topologi perangkat dari data inventaris aktual.
- Penjelasan edukatif tiap informasi.

**Contoh aman:**
1. Aktifkan Mode B.
2. Isi subnet rumah Anda (privat) dan centang konfirmasi.
3. Klik “Jalankan Refresh Pasif”.
4. Lihat event/perubahan di halaman Peristiwa.

## 6. Halaman Peristiwa Keamanan
- Daftar event lokal (mode change, scope, device, gateway/DNS/connection/interface, report).
- Filter berdasarkan jenis/severity/ack.
- Acknowledge event.

## 7. Halaman Pembelajaran & Kuis
- Lihat/simpan progres materi.
- Catat hasil kuis.
- Lihat “Jalur Belajar” rekomendasi (berdasarkan progres, kuis, audit terbaru).
- Materi berbahasa Indonesia, level pemula/menengah/lanjutan.

## 8. Halaman Lab Kesadaran Serangan (Mode C)
Semua data sintetis, tanpa jaringan nyata.

- **Evil Twin Simulator:** bandingkan AP asli/tiruan, indikator, keputusan pengguna.
- **MITM Simulator:** diagram alur, HTTP vs HTTPS, plaintext/ciphertext dummy, TLS/sertifikat.
- **Fake Login Awareness:** portal fiktif; **jangan masukkan password/OTP/data nyata**. Input dummy tidak dikirim/disimpan.
- **Public Wi-Fi Lab:** risiko hotspot publik, HTTPS/VPN, checklist.
- **Security Quiz:** pilih jawaban, nilai otomatis, lihat penjelasan.

## 9. Halaman Crypto Lab & PCAP (Mode C)
- **Enkripsi:** masukkan teks dummy → lihat ciphertext → didekripsi.
- **Hashing:** SHA-256; ubah 1 karakter → hash berubah.
- **Tanda Tangan Digital:** pesan dummy ditandatangani/diverifikasi; pesan diubah → verifikasi gagal.
- **PCAP Offline:** pilih file dari `samples/` (mis. `synthetic_lab.pcap`) lalu analisis metadata.
- Tidak ada capture langsung dan tidak menampilkan isi pesan pribadi.

## 10. Halaman Laporan
- Generate laporan audit HTML/PDF (Mode B).
- Lihat daftar laporan, unduh, hapus (Mode B).
- Laporan berisi skor transparan, temuan, rekomendasi, disclaimer (bukan sertifikasi).

## 11. Halaman Pengaturan
- Lihat mode aktif dan izin.
- Ubah mode dengan konfirmasi.
- Lihat info keamanan aplikasi (localhost, CSRF, cookie, batasan).

## 12. Contoh Penggunaan Aman
- Gunakan Mode B hanya pada jaringan rumah sendiri yang diotorisasi.
- Gunakan subnet privat yang benar.
- Gunakan data dummy pada lab/crypto.
- Jangan unggah PCAP berisi data sensitif pribadi.
- Jangan gunakan aplikasi untuk memantau/menyerang jaringan orang lain.

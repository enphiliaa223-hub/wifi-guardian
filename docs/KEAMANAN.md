# Dokumentasi Keamanan WiFi Guardian

## 1. Prinsip Keamanan
WiFi Guardian dirancang sebagai alat edukasi dan pertahanan lokal yang aman. Fokusnya adalah inspeksi pasif, simulasi sintetis, dan audit internal.

## 2. Batas yang Ditegakkan
- **Localhost only:** server bind ke `127.0.0.1`.
- **Mode guard:** aksi dibatasi Mode A/B/C.
- **CSRF protection:** token sesi untuk request pengubah data.
- **Origin check:** menolak origin yang tidak sesuai host lokal.
- **Input validation:** validasi ketat pada API.
- **No privileged ops:** tidak menjalankan sudo/operasi sistem berbahaya.
- **No router control:** tidak login/mengubah konfigurasi router.

## 3. Yang Tidak Dilakukan
Aplikasi ini **tidak** melakukan:
- Packet capture langsung.
- Deauthentication attack.
- Rogue/Evil Twin access point nyata.
- ARP spoofing / MITM nyata / intersepsi jaringan nyata.
- Pemindaian jaringan aktif/otomatis.
- Credential harvesting, pencurian password/token/cookie.
- Pengambilan isi pesan pribadi.
- Akses jaringan eksternal untuk fitur analisis.

## 4. Inspeksi Pasif
Inspeksi jaringan hanya membaca data lokal:
- interface/IP/subnet dari status sistem,
- gateway/DNS dari konfigurasi lokal,
- neighbor table lokal (pasif).

Monitoring mencatat perubahan berdasarkan snapshot pasif. Ini **bukan** IDS/IPS penuh.

## 5. Simulasi Sintetis
- Lab serangan memakai skenario sintetis di UI/API lokal.
- Crypto lab memakai data dummy.
- PCAP analyzer membaca file contoh offline dari `samples/`.
- Fake login adalah simulasi edukasi; input dummy tidak dikirim/disimpan sebagai kredensial.

## 6. Keterbatasan VirtualBox / Lingkungan VM
- Adapter Wi-Fi mungkin tidak tersedia; aplikasi menampilkan kondisi ini.
- Interface yang terlihat bisa virtual (`lo`, `docker0`, `eth0` NAT/host-only).
- Neighbor table bisa minim jika tidak ada trafik lokal.
- Hasil audit/monitoring bergantung pada lingkungan host.

## 7. Security Score
Security Score adalah hasil **audit internal transparan** berdasarkan aturan berbobot.
- Bukan sertifikasi keamanan.
- Bukan bukti aplikasi “100% aman”.
- Tidak menggantikan audit profesional/pentest berizin.

## 8. Rekomendasi Penggunaan Aman
- Gunakan hanya pada jaringan milik sendiri/lab yang diotorisasi.
- Jangan memasukkan data sensitif nyata ke demo.
- Jangan memakai PCAP berisi data pribadi.
- Simpan `data/` dengan permission yang sesuai.
- Hentikan aplikasi dengan `Ctrl+C` saat selesai.

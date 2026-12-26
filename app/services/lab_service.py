"""Data sintetis untuk Attack Awareness Lab (Tahap 6).

Semua skenario bersifat fiktif/edukatif. Tidak ada jaringan nyata,
tidak ada kredensial nyata, tidak ada intersepsi paket.
"""

from __future__ import annotations

from typing import Any

from ..core.errors import ForbiddenError, ValidationError
from ..core.modes import SafetyGuard
from ..services import mode_service

# ---------------------------------------------------------------------------
# Quiz (jawaban benar hanya dipakai server-side untuk penilaian)
# ---------------------------------------------------------------------------

QUIZ_QUESTIONS: list[dict[str, Any]] = [
    {
        "id": "q1",
        "question": "Anda melihat dua Wi-Fi bernama \"KopiRumah\". Satu terbuka, satu memakai WPA2. Mana yang lebih aman dipilih?",
        "choices": [
            {"id": "a", "text": "Yang terbuka karena lebih cepat terhubung"},
            {"id": "b", "text": "Yang WPA2 karena koneksi dienkripsi dan butuh kredensial sah"},
            {"id": "c", "text": "Keduanya sama saja karena namanya sama"},
            {"id": "d", "text": "Yang sinyalnya paling kuat"},
        ],
        "correct": "b",
        "explanation": "SSID bisa ditiru. Enkripsi WPA2/WPA3 dan kredensial yang benar membantu melindungi koneksi; sinyal kuat atau nama sama bukan bukti aman.",
    },
    {
        "id": "q2",
        "question": "Pada simulasi MITM, apa perbedaan utama HTTP dan HTTPS?",
        "choices": [
            {"id": "a", "text": "HTTP lebih cepat sehingga lebih aman"},
            {"id": "b", "text": "HTTPS mengenkripsi data dalam transit dengan TLS sehingga penyadap sulit membaca isi"},
            {"id": "c", "text": "HTTPS menyembunyikan nama website dari semua orang"},
            {"id": "d", "text": "HTTP otomatis memblokir phishing"},
        ],
        "correct": "b",
        "explanation": "HTTPS (TLS) mengenkripsi isi komunikasi. Itu bukan jaminan situsnya jujur, tetapi mencegah isi data dibaca/diubah dengan mudah saat transit.",
    },
    {
        "id": "q3",
        "question": "Ciri umum halaman captive portal palsu adalah...",
        "choices": [
            {"id": "a", "text": "Alamat domain tidak sesuai, desain menekan urgensi, dan meminta kredensial berlebihan"},
            {"id": "b", "text": "Selalu memakai HTTPS dengan sertifikat valid"},
            {"id": "c", "text": "Tidak pernah meminta input apa pun"},
            {"id": "d", "text": "Hanya muncul di jaringan rumah terpercaya"},
        ],
        "correct": "a",
        "explanation": "Portal palsu sering memalsukan tampilan, memakai domain/URL mencurigakan, dan mendorong pengguna memasukkan data sensitif.",
    },
    {
        "id": "q4",
        "question": "Saat memakai Wi-Fi publik, langkah paling aman untuk akun penting adalah...",
        "choices": [
            {"id": "a", "text": "Login ke semua akun agar cepat selesai"},
            {"id": "b", "text": "Mematikan pembaruan sistem"},
            {"id": "c", "text": "Gunakan HTTPS, hindari transaksi sensitif, dan pertimbangkan VPN tepercaya"},
            {"id": "d", "text": "Membagikan hotspot pribadi ke orang asing"},
        ],
        "correct": "c",
        "explanation": "Wi-Fi publik meningkatkan risiko penyadapan/pemalsuan. HTTPS dan VPN tepercaya mengurangi risiko, dan transaksi sensitif sebaiknya ditunda.",
    },
    {
        "id": "q5",
        "question": "Apa yang dimaksud Evil Twin?",
        "choices": [
            {"id": "a", "text": "Antivirus bawaan router"},
            {"id": "b", "text": "Hotspot palsu yang meniru nama/jaringan sah untuk menipu pengguna"},
            {"id": "c", "text": "Kabel jaringan cadangan"},
            {"id": "d", "text": "Metode enkripsi WPA3"},
        ],
        "correct": "b",
        "explanation": "Evil Twin adalah titik akses palsu yang meniru SSID/jaringan sah agar korban terhubung ke jaringan penyerang.",
    },
]


def _require_lab_access() -> None:
    mode = mode_service.get_current_mode()
    decision = SafetyGuard.can_open_isolated_lab(mode)
    if not decision.allowed:
        raise ForbiddenError(decision.reason, code="mode_forbidden")


def get_evil_twin_scenario() -> dict[str, Any]:
    _require_lab_access()
    return {
        "title": "Simulasi Evil Twin",
        "description": "Skenario sintetis: dua jaringan terlihat sama, tetapi satu adalah tiruan. Tidak ada access point nyata yang dibuat.",
        "legit_ap": {
            "ssid": "KafeNusantara-WiFi",
            "bssid": "B8:27:EB:11:22:33",
            "security": "WPA2-Personal",
            "encryption": "CCMP/AES",
            "channel": 6,
            "signal_dbm": -48,
            "captive_portal": False,
            "vendor": "Router sah kafe",
            "status": "Asli (terverifikasi)",
        },
        "evil_ap": {
            "ssid": "KafeNusantara-WiFi",
            "bssid": "66:77:88:99:AA:BB",
            "security": "Open",
            "encryption": "Tidak ada",
            "channel": 6,
            "signal_dbm": -35,
            "captive_portal": True,
            "vendor": "Tidak dikenal",
            "status": "Tiruan (mencurigakan)",
        },
        "indicators": [
            {"label": "SSID sama", "risk": "tinggi", "note": "Nama sama tidak berarti jaringan sama; SSID mudah ditiru."},
            {"label": "BSSID berbeda", "risk": "tinggi", "note": "Identitas perangkat akses berbeda dari router sah."},
            {"label": "Keamanan turun (Open)", "risk": "kritis", "note": "Jaringan asli WPA2, tiruan terbuka tanpa enkripsi."},
            {"label": "Sinyal lebih kuat", "risk": "sedang", "note": "Penyerang bisa mendekatkan hotspot palsu agar terlihat lebih menarik."},
            {"label": "Portal login muncul tiba-tiba", "risk": "tinggi", "note": "Portal bisa dipakai untuk memancing data pengguna."},
        ],
        "timeline": [
            {"step": 1, "title": "Pemindaian visual", "detail": "Pengguna melihat dua SSID dengan nama sama di daftar Wi-Fi."},
            {"step": 2, "title": "Godaan sinyal", "detail": "Hotspot tiruan memberi sinyal lebih kuat sehingga terlihat 'lebih bagus'."},
            {"step": 3, "title": "Koneksi", "detail": "Pengguna memilih jaringan terbuka tanpa memeriksa keamanan/BSSID."},
            {"step": 4, "title": "Portal palsu", "detail": "Halaman login palsu tampil dan meminta data sensitif (simulasi)."},
            {"step": 5, "title": "Dampak", "detail": "Jika nyata, data bisa disalahgunakan. Di lab ini tidak ada data nyata yang dikirim."},
        ],
        "decision_points": [
            {
                "id": "d1",
                "prompt": "Anda melihat 'KafeNusantara-WiFi' terbuka dengan sinyal lebih kuat. Apa tindakan paling aman?",
                "options": [
                    {"id": "a", "text": "Langsung konek karena sinyal kuat", "safe": False, "feedback": "Sinyal kuat bukan bukti aman; itu bisa taktik Evil Twin."},
                    {"id": "b", "text": "Tanya staf kafe SSID/BSSID resmi dan pilih WPA2", "safe": True, "feedback": "Benar. Verifikasi sumber jaringan dan gunakan enkripsi yang sah."},
                    {"id": "c", "text": "Masukkan password email di portal yang muncul", "safe": False, "feedback": "Jangan pernah memasukkan kredensial asli ke portal yang tidak terverifikasi."},
                ],
            },
            {
                "id": "d2",
                "prompt": "Portal minta 'login akun email untuk akses internet'. Apa respons aman?",
                "options": [
                    {"id": "a", "text": "Isi cepat agar bisa internetan", "safe": False, "feedback": "Ini pola umum phishing/captive portal palsu."},
                    {"id": "b", "text": "Tutup portal, putuskan koneksi, laporkan ke pengelola", "safe": True, "feedback": "Benar. Jangan kirim kredensial; verifikasi ke pengelola jaringan."},
                ],
            },
        ],
    }


def get_mitm_scenario() -> dict[str, Any]:
    _require_lab_access()
    return {
        "title": "Simulasi Man-in-the-Middle (MITM)",
        "description": "Diagram alur sintetis menunjukkan perbedaan HTTP (plaintext) dan HTTPS (terenkripsi TLS). Tidak ada lalu lintas nyata yang disadap.",
        "nodes": [
            {"id": "client", "label": "Klien", "icon": "laptop", "note": "Perangkat pengguna"},
            {"id": "attacker", "label": "Penyadap (MITM)", "icon": "warning", "note": "Posisi di tengah (simulasi)"},
            {"id": "router", "label": "Router/AP", "icon": "router", "note": "Jalur jaringan"},
            {"id": "server", "label": "Server", "icon": "server", "note": "Layanan tujuan"},
        ],
        "http_flow": {
            "label": "HTTP (tanpa TLS)",
            "encrypted": False,
            "request_plain": "GET /login HTTP/1.1\nusername=demo_user&password=contoh_saja",
            "request_seen": "GET /login HTTP/1.1\nusername=demo_user&password=contoh_saja",
            "response_plain": "HTTP/1.1 200 OK\nSet-Cookie: session=contoh_dummy",
            "response_seen": "HTTP/1.1 200 OK\nSet-Cookie: session=contoh_dummy",
            "risk": "Isi dapat dibaca/diubah jika ada penyadap di jalur.",
        },
        "https_flow": {
            "label": "HTTPS (TLS)",
            "encrypted": True,
            "request_plain": "POST /login HTTP/1.1\nusername=demo_user&password=contoh_saja",
            "request_seen": "17 03 03 00 5A 2F A9 8C ... (ciphertext terenkripsi)",
            "response_plain": "HTTP/1.1 200 OK\nSet-Cookie: session=contoh_dummy",
            "response_seen": "17 03 03 00 3B 91 C0 44 ... (ciphertext terenkripsi)",
            "risk": "Isi tersamarkan oleh TLS; penyerang tetap bisa melihat metadata terbatas (mis. domain/IP/ukuran), tetapi tidak isi plaintext.",
        },
        "tls_steps": [
            "ClientHello: klien menawarkan versi TLS dan cipher suite.",
            "ServerHello + Sertifikat: server mengirim identitas kriptografisnya.",
            "Verifikasi sertifikat: klien memeriksa CA, nama domain, masa berlaku.",
            "Pertukaran kunci: sesi kunci enkripsi dibuat (forward secrecy).",
            "Data aplikasi terenkripsi: HTTP berjalan di dalam terowongan TLS.",
        ],
        "certificate_checks": [
            "Nama domain cocok (CN/SAN).",
            "Sertifikat diterbitkan CA tepercaya.",
            "Sertifikat belum kedaluwarsa/dicabut.",
            "Rantai sertifikat lengkap dan valid.",
            "Peringatan browser tidak diabaikan.",
        ],
    }

def get_fake_login_scenario() -> dict[str, Any]:
    _require_lab_access()
    return {
        "title": "Simulasi Kesadaran Portal Login Palsu",
        "description": "Portal fiktif untuk latihan mengenali phishing. Input hanya diproses di browser sebagai dummy; server tidak menerima, menyimpan, atau memproses kredensial.",
        "portal": {
            "display_name": "WiFi Gratis Bandara",
            "fake_url": "http://wifi-bandara.login.example.test/signin",
            "real_brand_hint": "Portal resmi biasanya memakai domain institusi yang jelas dan HTTPS valid.",
            "form_fields": [
                {"name": "dummy_name", "label": "Nama (dummy)", "type": "text", "placeholder": "contoh: Budi"},
                {"name": "dummy_room", "label": "Kode akses (dummy)", "type": "text", "placeholder": "contoh: 12345"},
            ],
            "warning_banner": "SIMULASI EDUKASI: jangan masukkan password asli, PIN, OTP, atau data pribadi nyata.",
        },
        "phishing_signs": [
            {"sign": "URL/domain mencurigakan", "detail": "Domain tidak cocok dengan pemilik layanan resmi."},
            {"sign": "Tidak ada HTTPS/sertifikat tidak valid", "detail": "Data mudah disadap; browser memberi peringatan."},
            {"sign": "Meminta kredensial berlebihan", "detail": "Portal Wi-Fi sah jarang meminta password email/bank."},
            {"sign": "Bahasa mendesak/ancaman", "detail": "Tekanan waktu membuat pengguna lengah."},
            {"sign": "Tampilan mirip tapi detail salah", "detail": "Logo buram, ejaan salah, tautan tidak konsisten."},
        ],
        "safe_actions": [
            "Jangan masukkan kredensial asli pada portal yang tidak diverifikasi.",
            "Periksa URL dan sertifikat HTTPS.",
            "Minta informasi SSID/portal resmi ke petugas.",
            "Gunakan VPN tepercaya atau tunda login akun penting.",
            "Laporkan portal mencurigakan.",
        ],
    }


def get_public_wifi_scenario() -> dict[str, Any]:
    _require_lab_access()
    return {
        "title": "Laboratorium Risiko Wi-Fi Publik",
        "description": "Skenario sintetis penggunaan Wi-Fi publik/hotspot tidak tepercaya.",
        "scenarios": [
            {
                "id": "cafe",
                "name": "Kafe / Bandara",
                "risk_level": "sedang",
                "risks": ["Hotspot tiruan (Evil Twin)", "Sniffing pada HTTP", "Portal palsu"],
                "recommended": ["Pakai HTTPS", "Matikan auto-join", "Hindari transaksi sensitif"],
            },
            {
                "id": "hotel",
                "name": "Hotel",
                "risk_level": "sedang",
                "risks": ["Jaringan bersama tamu lain", "Perangkat tidak dikenal", "Portal login pihak ketiga"],
                "recommended": ["Verifikasi SSID ke resepsionis", "Gunakan VPN", "Logout setelah selesai"],
            },
            {
                "id": "unknown",
                "name": "Hotspot Tanpa Password Tidak Dikenal",
                "risk_level": "tinggi",
                "risks": ["Tidak ada enkripsi", "Pemantauan lalu lintas", "Pencurian sesi pada situs non-HTTPS"],
                "recommended": ["Jangan konek bila tidak perlu", "Pakai data seluler untuk akun penting", "Aktifkan firewall perangkat"],
            },
        ],
        "https_vs_http": {
            "http": "Data dapat dibaca pihak di jalur jaringan. Tidak cocok untuk login/data sensitif.",
            "https": "Data dienkripsi TLS. Tetap perlu memastikan domain benar agar tidak tertipu situs palsu.",
        },
        "vpn_notes": [
            "VPN tepercaya mengenkripsi lalu lintas dari perangkat ke server VPN.",
            "VPN bukan izin untuk memasukkan kredensial ke situs phishing.",
            "Pilih penyedia VPN tepercaya; VPN gratis tidak jelas bisa berisiko.",
        ],
        "checklist": [
            "Konfirmasi nama jaringan resmi.",
            "Nonaktifkan auto-connect dan file sharing.",
            "Pastikan situs memakai HTTPS dan sertifikat valid.",
            "Gunakan MFA untuk akun penting.",
            "Perbarui sistem dan browser.",
            "Hindari akses bank/email penting di hotspot tidak tepercaya.",
        ],
    }


def get_quiz_public() -> dict[str, Any]:
    _require_lab_access()
    return {
        "title": "Kuis Keamanan Jaringan",
        "description": "Jawab pertanyaan interaktif. Penilaian dihitung di server.",
        "pass_score": 70,
        "questions": [
            {"id": q["id"], "question": q["question"], "choices": q["choices"]}
            for q in QUIZ_QUESTIONS
        ],
    }


def grade_quiz(answers: dict[str, Any]) -> dict[str, Any]:
    _require_lab_access()
    if not isinstance(answers, dict):
        raise ValidationError("Format jawaban kuis tidak valid.", field="answers")

    allowed_ids = {q["id"] for q in QUIZ_QUESTIONS}
    unknown = [k for k in answers.keys() if k not in allowed_ids]
    if unknown:
        raise ValidationError(f"ID pertanyaan tidak dikenal: {unknown[0]}", field="answers")

    details = []
    correct_count = 0
    for q in QUIZ_QUESTIONS:
        qid = q["id"]
        selected = answers.get(qid)
        if selected is not None and not isinstance(selected, str):
            raise ValidationError("Jawaban harus berupa string.", field=f"answers.{qid}")
        is_correct = selected == q["correct"]
        if is_correct:
            correct_count += 1
        details.append({
            "id": qid,
            "question": q["question"],
            "selected": selected,
            "correct_answer": q["correct"],
            "is_correct": is_correct,
            "explanation": q["explanation"],
            "correct_text": next((c["text"] for c in q["choices"] if c["id"] == q["correct"]), ""),
            "selected_text": next((c["text"] for c in q["choices"] if c["id"] == selected), ""),
        })

    total = len(QUIZ_QUESTIONS)
    score = round((correct_count / total) * 100)
    passed = score >= 70
    return {
        "quiz_key": "attack-awareness",
        "correct_count": correct_count,
        "total_count": total,
        "score": score,
        "passed": passed,
        "details": details,
    }

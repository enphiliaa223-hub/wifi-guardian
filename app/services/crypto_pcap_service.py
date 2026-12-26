"""Crypto Lab & Offline PCAP Analysis (Tahap 7).

Semua data dummy/sintetis. PCAP dianalisis offline dari folder samples/.
Tidak ada capture jaringan, tidak ada akses jaringan eksternal.
"""

from __future__ import annotations

import base64
import hashlib
import os
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from ..core.config import BASE_DIR
from ..core.errors import ForbiddenError, NotFoundError, ValidationError
from ..core.modes import SafetyGuard
from ..services import mode_service

SAMPLES_DIR = (BASE_DIR / "samples").resolve()
MAX_PCAP_BYTES = 5 * 1024 * 1024
MAX_TEXT = 500


def _require_lab_access() -> None:
    mode = mode_service.get_current_mode()
    decision = SafetyGuard.can_open_isolated_lab(mode)
    if not decision.allowed:
        raise ForbiddenError(decision.reason, code="mode_forbidden")


def _clean_text(value: Any, field: str, *, max_len: int = MAX_TEXT) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"Field '{field}' harus berupa teks.", field=field)
    text = value.strip()
    if not text:
        raise ValidationError(f"Field '{field}' wajib diisi.", field=field)
    if len(text) > max_len:
        raise ValidationError(f"Field '{field}' terlalu panjang (maks {max_len} karakter).", field=field)
    # batasi karakter kontrol
    if any(ord(c) < 32 and c not in "\n\r\t" for c in text):
        raise ValidationError(f"Field '{field}' mengandung karakter tidak valid.", field=field)
    return text


def encryption_demo(plaintext: str) -> dict[str, Any]:
    _require_lab_access()
    plaintext = _clean_text(plaintext, "plaintext", max_len=200)
    key = Fernet.generate_key()
    f = Fernet(key)
    token = f.encrypt(plaintext.encode("utf-8"))
    decrypted = f.decrypt(token).decode("utf-8")
    return {
        "algorithm": "Fernet (AES-128-CBC + HMAC-SHA256)",
        "plaintext": plaintext,
        "key_b64": key.decode("utf-8"),
        "ciphertext": token.decode("utf-8"),
        "decrypted": decrypted,
        "notes": [
            "Plaintext adalah data asli yang bisa dibaca.",
            "Ciphertext adalah hasil enkripsi yang tampak acak.",
            "Kunci yang sama (simetris) dipakai untuk enkripsi dan dekripsi pada demo ini.",
            "Jangan gunakan kunci demo untuk data nyata.",
        ],
    }


def hashing_demo(text: str) -> dict[str, Any]:
    _require_lab_access()
    text = _clean_text(text, "text", max_len=200)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    # variasi 1 karakter untuk edukasi
    altered = text[:-1] + (chr(((ord(text[-1]) - 32 + 1) % 95) + 32)) if text else "A"
    altered_digest = hashlib.sha256(altered.encode("utf-8")).hexdigest()
    return {
        "algorithm": "SHA-256",
        "input": text,
        "hash_hex": digest,
        "altered_input": altered,
        "altered_hash_hex": altered_digest,
        "same": digest == altered_digest,
        "notes": [
            "Hash bersifat satu arah: dari hash tidak bisa dikembalikan ke teks asli dengan mudah.",
            "Perubahan kecil pada input menghasilkan hash yang sangat berbeda (avalanche effect).",
            "Hashing berbeda dari enkripsi: enkripsi bisa didekripsi dengan kunci, hash tidak untuk didekripsi.",
        ],
    }


def signature_demo(message: str) -> dict[str, Any]:
    _require_lab_access()
    message = _clean_text(message, "message", max_len=200)
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()

    signature = private_key.sign(
        message.encode("utf-8"),
        padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH),
        hashes.SHA256(),
    )
    sig_b64 = base64.b64encode(signature).decode("ascii")

    # verifikasi valid
    valid = True
    try:
        public_key.verify(
            signature,
            message.encode("utf-8"),
            padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH),
            hashes.SHA256(),
        )
    except Exception:
        valid = False

    # verifikasi tidak valid (pesan diubah)
    tampered = message + " (diubah)"
    tampered_valid = True
    try:
        public_key.verify(
            signature,
            tampered.encode("utf-8"),
            padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH),
            hashes.SHA256(),
        )
    except Exception:
        tampered_valid = False

    pub_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")

    return {
        "algorithm": "RSA-2048 + PSS + SHA-256",
        "message": message,
        "signature_b64": sig_b64[:120] + "...",
        "signature_length_bytes": len(signature),
        "public_key_pem_preview": "\n".join(pub_pem.strip().splitlines()[:4]) + "\n...",
        "verification_valid": {"message": message, "valid": valid},
        "verification_tampered": {"message": tampered, "valid": tampered_valid},
        "notes": [
            "Private key dipakai untuk menandatangani; private key harus dirahasiakan.",
            "Public key dipakai untuk memverifikasi; public key boleh dibagikan.",
            "Jika pesan berubah sedikit saja, verifikasi tanda tangan gagal.",
            "Tanda tangan digital memberi jaminan integritas dan autentikasi asal pesan.",
        ],
    }


def list_sample_pcaps() -> list[dict[str, Any]]:
    _require_lab_access()
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    items = []
    for p in sorted(SAMPLES_DIR.glob("*.pcap")):
        try:
            st = p.stat()
        except OSError:
            continue
        items.append({"name": p.name, "size_bytes": st.st_size})
    for p in sorted(SAMPLES_DIR.glob("*.pcapng")):
        try:
            st = p.stat()
        except OSError:
            continue
        items.append({"name": p.name, "size_bytes": st.st_size})
    return items


def analyze_pcap_sample(filename: str) -> dict[str, Any]:
    _require_lab_access()
    name = _clean_text(filename, "filename", max_len=120)
    # cegah path traversal
    if "/" in name or "\\" in name or ".." in name:
        raise ValidationError("Nama file tidak valid.", field="filename")
    if not (name.endswith(".pcap") or name.endswith(".pcapng")):
        raise ValidationError("Hanya file .pcap/.pcapng yang didukung.", field="filename")

    path = (SAMPLES_DIR / name).resolve()
    if SAMPLES_DIR not in path.parents and path != SAMPLES_DIR:
        raise ValidationError("File berada di luar folder samples.", field="filename")
    if not path.is_file():
        raise NotFoundError("File PCAP tidak ditemukan di folder samples.", code="pcap_not_found")
    size = path.stat().st_size
    if size > MAX_PCAP_BYTES:
        raise ValidationError("File PCAP terlalu besar untuk analisis lab.", field="filename")

    # analisis offline lokal
    from scapy.utils import rdpcap  # import lokal
    from scapy.layers.inet import IP, TCP, UDP, ICMP
    from scapy.layers.dns import DNS
    from scapy.layers.l2 import Ether

    packets = rdpcap(str(path))
    proto_counts: dict[str, int] = {}
    src_ips: dict[str, int] = {}
    dst_ips: dict[str, int] = {}
    rows = []
    total_bytes = 0

    for i, pkt in enumerate(packets[:200], start=1):
        total_bytes += len(pkt)
        proto = "OTHER"
        src = "-"
        dst = "-"
        info = ""
        if pkt.haslayer(DNS):
            proto = "DNS"
        elif pkt.haslayer(TCP):
            proto = "TCP"
            tcp = pkt[TCP]
            flags = str(tcp.flags)
            info = f"TCP {tcp.sport}->{tcp.dport} flags={flags}"
            if tcp.dport == 80 or tcp.sport == 80:
                info += " (HTTP port)"
            if tcp.dport == 443 or tcp.sport == 443:
                info += " (HTTPS/TLS port)"
        elif pkt.haslayer(UDP):
            proto = "UDP"
            udp = pkt[UDP]
            info = f"UDP {udp.sport}->{udp.dport}"
        elif pkt.haslayer(ICMP):
            proto = "ICMP"
            icmp = pkt[ICMP]
            info = f"ICMP type={icmp.type} code={icmp.code}"
        else:
            info = "Paket non-IP/metadata terbatas"

        if pkt.haslayer(IP):
            ip = pkt[IP]
            src = ip.src
            dst = ip.dst
            src_ips[src] = src_ips.get(src, 0) + 1
            dst_ips[dst] = dst_ips.get(dst, 0) + 1
        elif pkt.haslayer(Ether):
            src = pkt[Ether].src
            dst = pkt[Ether].dst

        proto_counts[proto] = proto_counts.get(proto, 0) + 1
        # jangan tampilkan payload/isi pesan pribadi; hanya metadata
        rows.append({
            "no": i,
            "protocol": proto,
            "src": src,
            "dst": dst,
            "length": len(pkt),
            "info": info[:160],
        })

    def top_n(d: dict[str, int], n: int = 5):
        return [{"value": k, "count": v} for k, v in sorted(d.items(), key=lambda x: (-x[1], x[0]))[:n]]

    return {
        "filename": name,
        "total_packets": len(packets),
        "shown_packets": len(rows),
        "total_bytes": total_bytes,
        "protocol_counts": top_n(proto_counts, 10),
        "top_source_ips": top_n(src_ips, 5),
        "top_destination_ips": top_n(dst_ips, 5),
        "packets": rows,
        "notes": [
            "Analisis dilakukan offline pada file di folder samples/ (tidak ada capture langsung).",
            "Yang ditampilkan hanya metadata (protokol, IP, port, ukuran, ringkasan).",
            "Isi payload/pesan pribadi tidak ditampilkan.",
            "File PCAP sintetis ini hanya untuk pembelajaran.",
        ],
    }

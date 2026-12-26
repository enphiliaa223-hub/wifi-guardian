"""Tes Crypto Lab & Offline PCAP Analysis (Tahap 7)."""

from __future__ import annotations

from pathlib import Path


def test_crypto_requires_mode_c(client):
    r = client.get("/api/crypto/pcap/samples")
    assert r.status_code == 403
    assert r.get_json()["error"]["code"] == "mode_forbidden"


def test_encryption_demo(client, mode_c, csrf_headers):
    r = client.post("/api/crypto/encrypt", json={"plaintext": "halo dummy"}, headers=csrf_headers)
    assert r.status_code == 200
    d = r.get_json()["data"]
    assert d["plaintext"] == "halo dummy"
    assert d["decrypted"] == "halo dummy"
    assert d["ciphertext"] != d["plaintext"]
    assert "Fernet" in d["algorithm"]
    assert len(d["notes"]) >= 2


def test_hash_demo(client, mode_c, csrf_headers):
    r = client.post("/api/crypto/hash", json={"text": "contoh-dummy"}, headers=csrf_headers)
    assert r.status_code == 200
    d = r.get_json()["data"]
    assert d["input"] == "contoh-dummy"
    assert len(d["hash_hex"]) == 64
    assert d["hash_hex"] != d["altered_hash_hex"]
    assert d["same"] is False


def test_signature_demo(client, mode_c, csrf_headers):
    r = client.post("/api/crypto/signature", json={"message": "pesan dummy"}, headers=csrf_headers)
    assert r.status_code == 200
    d = r.get_json()["data"]
    assert d["verification_valid"]["valid"] is True
    assert d["verification_tampered"]["valid"] is False
    assert "PRIVATE KEY" not in d["public_key_pem_preview"]
    assert "PUBLIC KEY" in d["public_key_pem_preview"]


def test_pcap_samples_and_analyze(client, mode_c, csrf_headers):
    # ensure sample exists
    sample = Path("samples/synthetic_lab.pcap")
    assert sample.exists()

    r = client.get("/api/crypto/pcap/samples")
    assert r.status_code == 200
    names = [x["name"] for x in r.get_json()["data"]]
    assert "synthetic_lab.pcap" in names

    a = client.post("/api/crypto/pcap/analyze", json={"filename": "synthetic_lab.pcap"}, headers=csrf_headers)
    assert a.status_code == 200
    d = a.get_json()["data"]
    assert d["filename"] == "synthetic_lab.pcap"
    assert d["total_packets"] > 0
    assert len(d["packets"]) > 0
    protos = {p["value"] for p in d["protocol_counts"]}
    assert {"DNS", "TCP", "ICMP"}.issubset(protos) or len(protos) >= 2
    # metadata only, no raw payload dump
    blob = str(d["packets"]).lower()
    assert "payload" not in blob
    assert "contoh rahasia" not in blob


def test_pcap_path_traversal_rejected(client, mode_c, csrf_headers):
    r = client.post("/api/crypto/pcap/analyze", json={"filename": "../app/db.py"}, headers=csrf_headers)
    assert r.status_code == 422
    r2 = client.post("/api/crypto/pcap/analyze", json={"filename": "/etc/passwd"}, headers=csrf_headers)
    assert r2.status_code == 422


def test_crypto_csrf_required(client, mode_c):
    r = client.post("/api/crypto/hash", json={"text": "x"})
    assert r.status_code == 400
    assert r.get_json()["error"]["code"] == "csrf_failed"

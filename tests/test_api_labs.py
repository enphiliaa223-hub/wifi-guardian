"""Tes API Attack Awareness Lab (Tahap 6, data sintetis)."""

from __future__ import annotations


def test_labs_require_mode_c(client):
    resp = client.get("/api/labs/evil-twin")
    assert resp.status_code == 403
    assert resp.get_json()["error"]["code"] == "mode_forbidden"


def test_evil_twin_scenario(client, mode_c):
    resp = client.get("/api/labs/evil-twin")
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["legit_ap"]["ssid"] == data["evil_ap"]["ssid"]
    assert data["legit_ap"]["security"] != data["evil_ap"]["security"]
    assert len(data["indicators"]) >= 4
    assert len(data["timeline"]) >= 4
    assert len(data["decision_points"]) >= 2
    # tidak ada instruksi serangan nyata
    blob = str(data).lower()
    assert "deauth" not in blob
    assert "aircrack" not in blob


def test_mitm_scenario_has_http_https(client, mode_c):
    resp = client.get("/api/labs/mitm")
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["http_flow"]["encrypted"] is False
    assert data["https_flow"]["encrypted"] is True
    assert "plaintext" in data["http_flow"]["label"].lower() or "http" in data["http_flow"]["label"].lower()
    assert "ciphertext" in data["https_flow"]["request_seen"].lower()
    assert "contoh_saja" in data["http_flow"]["request_seen"]  # plaintext terlihat
    assert "contoh_saja" not in data["https_flow"]["request_seen"]  # terenkripsi
    assert len(data["tls_steps"]) >= 4
    assert len(data["certificate_checks"]) >= 4


def test_fake_login_is_dummy_only(client, mode_c):
    resp = client.get("/api/labs/fake-login")
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    portal = data["portal"]
    assert "SIMULASI" in portal["warning_banner"].upper()
    # form fields harus dummy, bukan password nyata
    names = [f["name"] for f in portal["form_fields"]]
    assert all("password" not in n.lower() for n in names)
    assert all("otp" not in n.lower() for n in names)
    assert len(data["phishing_signs"]) >= 4
    assert len(data["safe_actions"]) >= 3


def test_public_wifi_scenario(client, mode_c):
    resp = client.get("/api/labs/public-wifi")
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert len(data["scenarios"]) >= 3
    assert "https" in data["https_vs_http"]
    assert len(data["vpn_notes"]) >= 2
    assert len(data["checklist"]) >= 5


def test_quiz_get_and_grade(client, mode_c, csrf_headers):
    resp = client.get("/api/labs/quiz")
    assert resp.status_code == 200
    quiz = resp.get_json()["data"]
    assert len(quiz["questions"]) >= 5
    # jawaban benar tidak bocor
    for q in quiz["questions"]:
        assert "correct" not in q

    # salah semua
    bad = client.post("/api/labs/quiz/grade", json={"answers": {q["id"]: "x" for q in quiz["questions"]}}, headers=csrf_headers)
    assert bad.status_code == 200
    b = bad.get_json()["data"]
    assert b["score"] == 0
    assert b["passed"] is False
    assert len(b["details"]) == len(quiz["questions"])

    # benar semua (kita tahu kunci dari service; tapi jangan hardcode di API publik)
    # ambil kunci lewat grading satu per satu tidak praktis; gunakan known answers
    answers = {"q1": "b", "q2": "b", "q3": "a", "q4": "c", "q5": "b"}
    ok = client.post("/api/labs/quiz/grade", json={"answers": answers}, headers=csrf_headers)
    assert ok.status_code == 200
    d = ok.get_json()["data"]
    assert d["score"] == 100
    assert d["passed"] is True
    assert d["correct_count"] == d["total_count"]


def test_quiz_grade_validation(client, mode_c, csrf_headers):
    # tanpa csrf
    resp = client.post("/api/labs/quiz/grade", json={"answers": {}})
    assert resp.status_code == 400
    # field asing
    resp2 = client.post("/api/labs/quiz/grade", json={"answers": {}, "extra": 1}, headers=csrf_headers)
    assert resp2.status_code == 422
    # jawaban bukan objek
    resp3 = client.post("/api/labs/quiz/grade", json={"answers": []}, headers=csrf_headers)
    assert resp3.status_code == 422
    # id pertanyaan tidak dikenal
    resp4 = client.post("/api/labs/quiz/grade", json={"answers": {"nope": "a"}}, headers=csrf_headers)
    assert resp4.status_code == 422

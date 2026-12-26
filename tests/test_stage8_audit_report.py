"""Tes Tahap 8: auditor, report generator, learning path."""

from __future__ import annotations

from pathlib import Path


def test_security_auditor_returns_transparent_score(app):
    with app.app_context():
        from app.services.security_auditor import run_audit
        audit = run_audit()
        assert 0 <= audit["score"] <= 100
        assert audit["summary"]["total"] == len(audit["checks"])
        assert "disclaimer" in audit
        assert "sertifikasi" in audit["disclaimer"].lower() or "tidak menjamin" in audit["disclaimer"].lower()
        cats = {c["category"] for c in audit["checks"]}
        assert "CSRF" in cats
        assert "Database" in cats
        assert "Jaringan Lokal" in cats
        # no external scan fields
        blob = str(audit).lower()
        assert "nmap" not in blob
        assert "scan jaringan" not in blob


def test_generate_report_and_download(client, mode_b, csrf_headers, app):
    r = client.post("/api/reports/generate", json={"format": "html"}, headers=csrf_headers)
    assert r.status_code == 201
    data = r.get_json()["data"]
    report = data["report"]
    audit = data["audit"]
    assert report["report_format"] in {"html", "pdf"}
    assert report["overall_score"] == audit["score"]
    assert report["file_name"]

    # file exists
    with app.app_context():
        cfg = app.config["APP_CONFIG"]
        p = Path(cfg.reports_dir) / report["file_name"]
        assert p.exists()
        content = p.read_text(encoding="utf-8", errors="ignore")
        assert "Laporan Audit Keamanan" in content
        assert "Disclaimer" in content

    dl = client.get(f"/api/reports/{report['id']}/download")
    assert dl.status_code == 200
    assert len(dl.data) > 100

    latest = client.get("/api/reports/latest-audit")
    assert latest.status_code == 200
    latest_data = latest.get_json()["data"]
    assert latest_data["report"]["id"] == report["id"]
    assert latest_data["audit"]["score"] == audit["score"]


def test_generate_report_requires_mode_b(client, csrf_headers):
    r = client.post("/api/reports/generate", json={"format": "html"}, headers=csrf_headers)
    assert r.status_code == 403


def test_learning_path_endpoint(client):
    r = client.get("/api/learning/path")
    assert r.status_code == 200
    data = r.get_json()["data"]
    assert len(data["modules"]) >= 5
    levels = {m["level"] for m in data["modules"]}
    assert {"pemula", "menengah", "lanjutan"}.issubset(levels)
    assert "progress_summary" in data
    assert isinstance(data["recommended_keys"], list)

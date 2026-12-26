"""Generator laporan audit (Tahap 8)."""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any

from ..core.config import BASE_DIR
from ..core.errors import NotFoundError, ValidationError
from ..core.time_utils import utc_now
from ..db import get_db
from . import report_service, security_auditor


def _reports_dir() -> Path:
    # gunakan data/reports dari config runtime
    from flask import current_app
    cfg = current_app.config.get("APP_CONFIG")
    if cfg is not None:
        return cfg.reports_dir
    return (BASE_DIR / "data" / "reports").resolve()


def _render_html(audit: dict[str, Any]) -> str:
    rows = []
    for c in audit.get("checks", []):
        status = c.get("status")
        color = "#1a7f4b" if status == "ok" else "#b26a00" if status == "warn" else "#b42318"
        rows.append(
            "<tr>"
            f"<td>{html.escape(str(c.get('category','')))}</td>"
            f"<td>{html.escape(str(c.get('name','')))}</td>"
            f"<td style='color:{color};font-weight:700'>{html.escape(str(status).upper())}</td>"
            f"<td>{html.escape(str(c.get('detail','')))}</td>"
            f"<td>{html.escape(str(c.get('recommendation','')))}</td>"
            "</tr>"
        )
    recs = "".join(f"<li>{html.escape(r)}</li>" for r in audit.get("recommendations", [])) or "<li>Tidak ada rekomendasi mendesak.</li>"
    summary = audit.get("summary", {})
    return f"""<!doctype html>
<html lang="id"><head><meta charset="utf-8"><title>Laporan Audit WiFi Guardian</title>
<style>
body{{font-family:Arial,sans-serif;margin:24px;color:#1f2937;line-height:1.45}}
h1,h2{{margin:0 0 8px}} .meta{{color:#4b5563;margin-bottom:16px}}
.card{{border:1px solid #d1d5db;padding:12px;margin:12px 0;border-radius:6px}}
table{{width:100%;border-collapse:collapse;font-size:13px}} th,td{{border:1px solid #d1d5db;padding:8px;vertical-align:top}} th{{background:#f3f4f6;text-align:left}}
.score{{font-size:28px;font-weight:800}} .disclaimer{{background:#fff7ed;border:1px solid #fed7aa;padding:10px;margin-top:16px}}
</style></head><body>
<h1>Laporan Audit Keamanan — WiFi Guardian</h1>
<div class="meta">Waktu pemeriksaan: {html.escape(str(audit.get('generated_at','-')))}</div>
<div class="card"><div>Skor internal (aturan transparan)</div><div class="score">{audit.get('score',0)}/100 — {html.escape(str(audit.get('grade','')))}</div>
<div>OK: {summary.get('ok',0)} | Peringatan: {summary.get('warn',0)} | Gagal: {summary.get('fail',0)} | Total: {summary.get('total',0)}</div></div>
<div class="card"><h2>Rekomendasi Utama</h2><ul>{recs}</ul></div>
<div class="card"><h2>Detail Pemeriksaan</h2>
<table><thead><tr><th>Kategori</th><th>Pemeriksaan</th><th>Status</th><th>Detail</th><th>Rekomendasi</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<div class="disclaimer"><strong>Disclaimer:</strong> {html.escape(str(audit.get('disclaimer','')))}</div>
</body></html>"""


def generate_audit_report(report_format: str = "pdf") -> dict[str, Any]:
    if report_format not in {"pdf", "html"}:
        raise ValidationError("Format laporan harus 'html' atau 'pdf'.", field="report_format")

    audit = security_auditor.run_audit()
    reports_dir = _reports_dir()
    reports_dir.mkdir(parents=True, exist_ok=True)
    ts = utc_now().replace(":", "").replace("-", "").replace("T", "_").replace("Z", "")
    base_name = f"audit_{ts}_{audit.get('score',0)}"
    html_content = _render_html(audit)

    final_format = report_format
    file_name = f"{base_name}.{final_format}"
    file_path = reports_dir / file_name

    if report_format == "pdf":
        try:
            from weasyprint import HTML  # type: ignore
            HTML(string=html_content).write_pdf(str(file_path))
        except Exception:
            # fallback aman ke HTML
            final_format = "html"
            file_name = f"{base_name}.html"
            file_path = reports_dir / file_name
            file_path.write_text(html_content, encoding="utf-8")
    else:
        file_path.write_text(html_content, encoding="utf-8")

    summary = f"Skor {audit.get('score',0)}/100 ({audit.get('grade','')}). OK:{audit['summary']['ok']} Warn:{audit['summary']['warn']} Fail:{audit['summary']['fail']}."
    report = report_service.create_report(
        title=f"Audit Keamanan Internal {audit.get('generated_at','')[:19].replace('T',' ')} UTC",
        report_format=final_format,
        summary=summary,
        overall_score=int(audit.get("score", 0)),
        file_name=file_name,
        report_type="security_assessment",
    )
    # simpan detail audit sebagai sidecar json untuk tampilan detail
    sidecar = file_path.with_suffix(file_path.suffix + ".json")
    try:
        import json
        sidecar.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    return {"report": report, "audit": audit}


def get_report_file_path(report_id: int) -> Path:
    report = report_service.get_report(report_id)
    name = report.get("file_name")
    if not name:
        raise NotFoundError("File laporan tidak tersedia.", code="report_file_not_found")
    path = (_reports_dir() / name).resolve()
    reports_dir = _reports_dir().resolve()
    if reports_dir not in path.parents:
        raise NotFoundError("File laporan tidak valid.", code="report_file_not_found")
    if not path.exists() or not path.is_file():
        raise NotFoundError("File laporan tidak ditemukan di disk.", code="report_file_not_found")
    return path


def get_latest_audit_summary() -> dict[str, Any] | None:
    reports, _total = report_service.list_reports(limit=10, offset=0)
    for r in reports:
        if r.get("file_name"):
            sidecar = (_reports_dir() / (str(r["file_name"]) + ".json"))
            if sidecar.exists():
                try:
                    import json
                    data = json.loads(sidecar.read_text(encoding="utf-8"))
                    return {"report": r, "audit": data}
                except Exception:
                    continue
    # fallback: run lightweight? no, avoid side effects. return latest metadata
    if reports:
        return {"report": reports[0], "audit": None}
    return None

/* WiFi Guardian — halaman Laporan Keamanan.
   Hanya menampilkan metadata laporan; pembuatan berkas belum aktif (Tahap 8). */
(function () {
  "use strict";

  const WG = window.WG;
  if (!WG) return;

  const state = {
    mode: null,
    canDelete: false,
    limit: 10,
    offset: 0,
    total: 0,
    items: [],
    requestId: 0,
  };

  function byId(id) {
    return document.getElementById(id);
  }

  function setText(id, value) {
    const node = byId(id);
    if (node) node.textContent = String(value);
  }

  function truncate(value, maxLength) {
    const clean = String(value === undefined || value === null ? "" : value).trim();
    if (clean.length <= maxLength) return clean;
    return clean.slice(0, Math.max(1, maxLength - 1)) + "…";
  }

  function setBadge(id, textValue, variant, iconName) {
    const badge = byId(id);
    if (!badge) return;
    badge.className = "badge badge-" + variant;
    WG.clear(badge);
    if (iconName) badge.appendChild(WG.icon(iconName, 12));
    badge.appendChild(document.createTextNode(String(textValue)));
  }

  /* ------------------------------------------------------------------ */
  /* Mode & kelayakan hapus                                               */
  /* ------------------------------------------------------------------ */

  function renderEligibility(status) {
    if (status === "loading") {
      setBadge("reports-delete-eligibility", "Memeriksa izin…", "neutral");
      return;
    }
    if (status === "error") {
      setBadge(
        "reports-delete-eligibility",
        "Mode tidak dapat diperiksa · hanya baca",
        "warning",
        "alert"
      );
      return;
    }
    if (state.canDelete) {
      setBadge(
        "reports-delete-eligibility",
        "Mode B · penghapusan diizinkan",
        "success",
        "check"
      );
    } else {
      setBadge(
        "reports-delete-eligibility",
        "Hanya baca · Mode B diperlukan untuk menghapus",
        "warning",
        "lock"
      );
    }
  }

  async function loadModeState() {
    try {
      const mode = await WG.getModeState(true);
      state.mode = mode;
      state.canDelete = Boolean(
        mode && mode.permissions && mode.permissions.can_inspect_network
      );
      renderEligibility("ready");
    } catch (error) {
      state.mode = null;
      state.canDelete = false;
      renderEligibility("error");
    }
  }

  /* ------------------------------------------------------------------ */
  /* Statistik                                                            */
  /* ------------------------------------------------------------------ */

  function setStatWithNote(id, value, note) {
    const node = byId(id);
    if (!node) return;
    node.textContent = String(value);
    if (note) node.setAttribute("title", note);
  }

  async function loadStats() {
    try {
      const payload = await WG.api("GET", "/api/reports", {
        query: { limit: 200, offset: 0 },
      });
      const items = Array.isArray(payload.data) ? payload.data : [];
      const meta = payload.meta || {};
      const total = typeof meta.total === "number" ? meta.total : items.length;
      const htmlCount = items.filter((item) => item.report_format === "html").length;
      const pdfCount = items.filter((item) => item.report_format === "pdf").length;
      const latest = items.length ? items[0].generated_at : null;
      const partial = total > items.length;

      setStatWithNote(
        "report-stat-total",
        total,
        partial
          ? "Total metadata laporan tersimpan"
          : "Total metadata laporan tersimpan"
      );
      setStatWithNote(
        "report-stat-html",
        htmlCount,
        partial
          ? "Dihitung dari " + items.length + " metadata terbaru"
          : "Jumlah metadata berformat HTML"
      );
      setStatWithNote(
        "report-stat-pdf",
        pdfCount,
        partial
          ? "Dihitung dari " + items.length + " metadata terbaru"
          : "Jumlah metadata berformat PDF"
      );
      setText("report-stat-latest", latest ? WG.formatDate(latest) : "Belum ada");
      setText(
        "report-stat-latest-sub",
        latest
          ? "Terakhir dibuat " + WG.formatDateTime(latest)
          : "Belum ada metadata laporan"
      );
    } catch (error) {
      ["report-stat-total", "report-stat-html", "report-stat-pdf"].forEach((id) =>
        setStatWithNote(id, "—", "")
      );
      setText("report-stat-latest", "—");
      setText("report-stat-latest-sub", "Gagal memuat metadata laporan");
      throw error;
    }
  }

  /* ------------------------------------------------------------------ */
  /* Tabel laporan                                                        */
  /* ------------------------------------------------------------------ */

  function showLoading() {
    setText("reports-total-label", "Memuat metadata laporan…");
    byId("reports-table-wrap").hidden = false;
    byId("reports-empty").hidden = true;
    byId("reports-pagination").hidden = true;
    const tbody = byId("reports-table-body");
    WG.clear(tbody);
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 8;
    const block = document.createElement("div");
    block.className = "loading-block";
    block.appendChild(
      WG.text("span", "skeleton skeleton-text", "Memuat daftar laporan…")
    );
    cell.appendChild(block);
    row.appendChild(cell);
    tbody.appendChild(row);
  }

  function formatVariant(format) {
    return format === "pdf" ? "violet" : "info";
  }

  function statusVariant(status) {
    return status === "failed" ? "danger" : "success";
  }

  function renderRows(items) {
    const tbody = byId("reports-table-body");
    WG.clear(tbody);

    items.forEach((report) => {
      const row = document.createElement("tr");

      // Judul
      const titleCell = document.createElement("td");
      const stack = document.createElement("div");
      stack.className = "cell-stack";
      const title = document.createElement("span");
      title.className = "cell-primary";
      title.textContent = report.title || "Laporan tanpa judul";
      if (report.title) title.title = report.title;
      stack.appendChild(title);
      if (report.summary) {
        const summary = document.createElement("div");
        summary.className = "cell-sub";
        summary.textContent = truncate(report.summary, 110);
        summary.title = report.summary;
        stack.appendChild(summary);
      }
      titleCell.appendChild(stack);
      row.appendChild(titleCell);

      // Jenis
      const typeCell = document.createElement("td");
      typeCell.textContent = WG.labelOf("reportType", report.report_type);
      row.appendChild(typeCell);

      // Format
      const formatCell = document.createElement("td");
      formatCell.appendChild(
        WG.badge(
          WG.labelOf("reportFormat", report.report_format),
          formatVariant(report.report_format)
        )
      );
      row.appendChild(formatCell);

      // Status
      const statusCell = document.createElement("td");
      statusCell.appendChild(
        WG.badge(
          WG.labelOf("reportStatus", report.status),
          statusVariant(report.status),
          report.status === "failed" ? "alert" : "check"
        )
      );
      row.appendChild(statusCell);

      // Skor
      const scoreCell = document.createElement("td");
      scoreCell.textContent =
        report.overall_score === null || report.overall_score === undefined
          ? "—"
          : report.overall_score + " / 100";
      row.appendChild(scoreCell);

      // Nama berkas
      const fileCell = document.createElement("td");
      if (report.file_name) {
        fileCell.appendChild(WG.text("code", "", report.file_name));
      } else {
        fileCell.textContent = "—";
      }
      row.appendChild(fileCell);

      // Dibuat
      const dateCell = document.createElement("td");
      dateCell.textContent = WG.formatDateTime(report.generated_at);
      row.appendChild(dateCell);

      // Aksi
      const actionCell = document.createElement("td");
      actionCell.className = "td-actions";
      const group = document.createElement("div");
      group.className = "action-group";

      const detailBtn = document.createElement("button");
      detailBtn.type = "button";
      detailBtn.className = "btn btn-ghost btn-sm";
      detailBtn.appendChild(WG.icon("info", 14));
      detailBtn.appendChild(document.createTextNode("Detail"));
      detailBtn.addEventListener("click", () => openDetail(report.id));
      group.appendChild(detailBtn);

      const dlBtn = document.createElement("a");
      dlBtn.className = "btn btn-ghost btn-sm";
      if (report.file_name) {
        dlBtn.href = "/api/reports/" + report.id + "/download";
        dlBtn.appendChild(WG.icon("file", 14));
        dlBtn.appendChild(document.createTextNode("Unduh"));
      } else {
        dlBtn.href = "#";
        dlBtn.className = "btn btn-ghost btn-sm";
        dlBtn.setAttribute("aria-disabled", "true");
        dlBtn.appendChild(WG.icon("file", 14));
        dlBtn.appendChild(document.createTextNode("Unduh"));
        dlBtn.addEventListener("click", (e)=>{ e.preventDefault(); WG.toast("File laporan belum tersedia.", "warning"); });
      }
      group.appendChild(dlBtn);

      const deleteBtn = document.createElement("button");
      deleteBtn.type = "button";
      if (state.canDelete) {
        deleteBtn.className = "btn btn-danger-ghost btn-sm";
        deleteBtn.appendChild(WG.icon("trash", 14));
        deleteBtn.appendChild(document.createTextNode("Hapus"));
        deleteBtn.addEventListener("click", () => removeReport(report));
      } else {
        deleteBtn.className = "btn btn-ghost btn-sm";
        deleteBtn.disabled = true;
        deleteBtn.appendChild(WG.icon("lock", 14));
        deleteBtn.appendChild(document.createTextNode("Hapus"));
        deleteBtn.setAttribute(
          "title",
          "Penghapusan laporan hanya diizinkan pada Mode B"
        );
      }
      group.appendChild(deleteBtn);

      actionCell.appendChild(group);
      row.appendChild(actionCell);
      tbody.appendChild(row);
    });
  }

  function setPagination(total) {
    const pagination = byId("reports-pagination");
    if (total === 0) {
      pagination.hidden = true;
      return;
    }
    pagination.hidden = false;
    const offset = state.offset;
    const end = offset + state.items.length;
    setText(
      "reports-page-info",
      "Menampilkan " +
        (offset + 1) +
        "–" +
        end +
        " dari " +
        total +
        " metadata laporan"
    );
    byId("reports-prev").disabled = offset <= 0;
    byId("reports-next").disabled = offset + state.limit >= total;
  }

  async function loadList() {
    const requestId = ++state.requestId;
    showLoading();

    try {
      const payload = await WG.api("GET", "/api/reports", {
        query: { limit: state.limit, offset: state.offset },
      });
      if (requestId !== state.requestId) return;

      const items = Array.isArray(payload.data) ? payload.data : [];
      const meta = payload.meta || {};
      const total = typeof meta.total === "number" ? meta.total : items.length;

      if (items.length === 0 && total > 0 && state.offset > 0) {
        state.offset = Math.max(
          0,
          Math.floor((total - 1) / state.limit) * state.limit
        );
        await loadList();
        return;
      }

      state.items = items;
      state.total = total;
      setText(
        "reports-total-label",
        total === 0
          ? "0 metadata laporan tersimpan"
          : total + " metadata laporan tersimpan"
      );

      const wrap = byId("reports-table-wrap");
      const empty = byId("reports-empty");
      if (total === 0) {
        wrap.hidden = true;
        WG.clear(byId("reports-table-body"));
        empty.hidden = false;
        setText(
          "reports-empty-text",
          "Belum ada laporan. Klik 'Buat Laporan PDF' (Mode B) untuk menghasilkan audit internal lokal."
        );
        setPagination(0);
        return;
      }

      wrap.hidden = false;
      empty.hidden = true;
      renderRows(items);
      setPagination(total);
    } catch (error) {
      if (requestId !== state.requestId) return;
      state.items = [];
      state.total = 0;
      byId("reports-table-wrap").hidden = false;
      const tbody = byId("reports-table-body");
      WG.clear(tbody);
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 8;
      cell.appendChild(
        WG.errorBlock(error.message || "Daftar laporan tidak dapat dimuat.")
      );
      row.appendChild(cell);
      tbody.appendChild(row);
      byId("reports-empty").hidden = true;
      byId("reports-pagination").hidden = true;
      setText("reports-total-label", "Gagal memuat laporan");
      WG.toast(error.message || "Daftar laporan tidak dapat dimuat.", "danger");
    }
  }

  /* ------------------------------------------------------------------ */
  /* Detail & hapus                                                       */
  /* ------------------------------------------------------------------ */

  function showReportDetail(report) {
    const rows = [
      { label: "ID Laporan", value: report.id !== undefined ? "#" + report.id : "—" },
      { label: "Judul", value: report.title || "—", full: true },
      { label: "Jenis laporan", value: WG.labelOf("reportType", report.report_type) },
      { label: "Format", value: WG.labelOf("reportFormat", report.report_format) },
      { label: "Status", value: WG.labelOf("reportStatus", report.status) },
      {
        label: "Skor keseluruhan",
        value:
          report.overall_score === null || report.overall_score === undefined
            ? "—"
            : report.overall_score + " / 100",
      },
      { label: "Nama berkas", value: report.file_name || "—" },
      { label: "Waktu dibuat", value: WG.formatDateTime(report.generated_at) },
      { label: "Ringkasan", value: report.summary || "—", full: true },
    ];
    WG.showDetail({
      eyebrow: "Laporan Keamanan",
      title: report.title || "Detail Laporan",
      subtitle: "Laporan #" + report.id,
      rows: rows,
    });
  }

  async function openDetail(id) {
    try {
      const payload = await WG.api("GET", "/api/reports/" + id);
      showReportDetail(payload.data);
    } catch (error) {
      WG.toast(error.message || "Detail laporan tidak dapat dimuat.", "danger");
    }
  }

  async function removeReport(report) {
    if (!state.canDelete) {
      WG.toast(
        "Penghapusan laporan hanya diizinkan pada Mode B (Pertahanan Jaringan Rumah).",
        "warning"
      );
      return;
    }
    const confirmed = await WG.confirm({
      title: "Hapus Metadata Laporan",
      message:
        'Hapus metadata laporan "' +
        (report.title || "Laporan #" + report.id) +
        '"? Tindakan ini tidak dapat dibatalkan dan hanya menghapus catatan metadata di database lokal.',
      confirmLabel: "Hapus Laporan",
      danger: true,
    });
    if (!confirmed) return;

    try {
      await WG.api("DELETE", "/api/reports/" + report.id);
      WG.toast("Metadata laporan berhasil dihapus.", "success");
      if (state.items.length === 1 && state.offset > 0) {
        state.offset = Math.max(0, state.offset - state.limit);
      }
    } catch (error) {
      WG.toast(error.message || "Metadata laporan tidak dapat dihapus.", "danger");
      if (error && error.code === "mode_forbidden") {
        await loadModeState();
      }
    }
    await refreshData();
  }

  /* ------------------------------------------------------------------ */
  /* Inisialisasi                                                         */
  /* ------------------------------------------------------------------ */

  async function refreshData() {
    const results = await Promise.allSettled([loadStats(), loadList()]);
    const failed = results.find((result) => result.status === "rejected");
    if (
      failed &&
      failed.reason &&
      (failed.reason.code === "mode_forbidden" || failed.reason.status === 403)
    ) {
      await loadModeState();
      await loadList();
    }
  }

  async function refreshAll() {
    await loadModeState();
    await refreshData();
  }

  async function generateReport(format) {
    if (!state.canDelete) {
      WG.toast("Pembuatan laporan memerlukan Mode B.", "warning");
      return;
    }
    try {
      const res = await WG.api("POST", "/api/reports/generate", { body: { format: format } });
      WG.toast("Laporan berhasil dibuat.", "success");
      await refreshData();
      const report = res.data && res.data.report;
      if (report && report.id) {
        window.location.href = "/api/reports/" + report.id + "/download";
      }
    } catch (err) {
      WG.toast(err.message || "Gagal membuat laporan.", "danger");
      if (err && err.code === "mode_forbidden") await loadModeState();
    }
  }

  function bindEvents() {
    byId("reports-refresh-btn").addEventListener("click", refreshAll);
    const pdfBtn = byId("reports-generate-pdf");
    if (pdfBtn) pdfBtn.addEventListener("click", () => generateReport("pdf"));
    const htmlBtn = byId("reports-generate-html");
    if (htmlBtn) htmlBtn.addEventListener("click", () => generateReport("html"));
    byId("reports-prev").addEventListener("click", () => {
      if (state.offset <= 0) return;
      state.offset = Math.max(0, state.offset - state.limit);
      loadList();
    });
    byId("reports-next").addEventListener("click", () => {
      if (state.offset + state.limit >= state.total) return;
      state.offset += state.limit;
      loadList();
    });
  }

  function boot() {
    bindEvents();
    renderEligibility("loading");
    refreshAll();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();

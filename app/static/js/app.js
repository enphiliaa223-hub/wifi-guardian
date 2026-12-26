/* WiFi Guardian — inti antarmuka lokal.
   Menangani sesi/CSRF, mode keselamatan, dialog, toast, dan util DOM aman. */
(function () {
  "use strict";

  const FLASH_KEY = "wg_flash_v1";
  const SVG_NS = "http://www.w3.org/2000/svg";

  const state = {
    session: null,
    modeState: null,
  };

  const labels = {
    severity: {
      info: "Info",
      warning: "Peringatan",
      critical: "Kritis",
    },
    eventType: {
      mode_changed: "Perubahan Mode",
      network_scope_authorized: "Otorisasi Subnet",
      network_scope_revoked: "Pencabutan Subnet",
      device_appeared: "Perangkat Muncul",
      device_disappeared: "Perangkat Terputus",
      device_updated: "Perangkat Diperbarui",
      device_removed: "Perangkat Dihapus",
      interface_changed: "Antarmuka Berubah",
      gateway_changed: "Gateway Berubah",
      dns_changed: "DNS Berubah",
      connection_lost: "Koneksi Terputus",
      connection_restored: "Koneksi Pulih",
      security_warning: "Peringatan Keamanan",
      report_generated: "Laporan Dibuat",
    },
    deviceType: {
      unknown: "Tidak diketahui",
      router: "Router",
      computer: "Komputer",
      laptop: "Laptop",
      phone: "Ponsel",
      tablet: "Tablet",
      printer: "Printer",
      tv: "TV",
      iot: "Perangkat IoT",
      server: "Server",
      guest: "Tamu",
    },
    deviceStatus: {
      online: "Online",
      offline: "Offline",
      unknown: "Tidak diketahui",
    },
    deviceSource: {
      passive: "Pasif",
      active: "Aktif",
      manual: "Manual",
    },
    eventSource: {
      api: "API lokal",
      inventory: "Inventaris",
      system: "Sistem",
      reports: "Laporan",
      monitoring: "Pemantauan",
      manual: "Manual",
    },
    reportType: {
      security_assessment: "Penilaian Keamanan",
      educational: "Edukasi",
    },
    reportFormat: {
      html: "HTML",
      pdf: "PDF",
    },
    reportStatus: {
      generated: "Dibuat",
      failed: "Gagal",
    },
    learningStatus: {
      in_progress: "Sedang berjalan",
      completed: "Selesai",
    },
    learningLevel: {
      1: "Level 1",
      2: "Level 2",
      3: "Level 3",
      4: "Level 4",
      5: "Level 5",
    },
  };

  class ApiError extends Error {
    constructor(status, code, message, fields) {
      super(message || "Permintaan tidak dapat diproses.");
      this.name = "ApiError";
      this.status = status;
      this.code = code || "request_failed";
      this.fields = fields || {};
    }
  }

  function qs(selector, root) {
    return (root || document).querySelector(selector);
  }

  function qsa(selector, root) {
    return Array.from((root || document).querySelectorAll(selector));
  }

  function clear(element) {
    if (!element) return element;
    while (element.firstChild) element.removeChild(element.firstChild);
    return element;
  }

  function text(tag, className, value) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (value !== undefined && value !== null) node.textContent = String(value);
    return node;
  }

  function icon(name, size) {
    const svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("class", "icon");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("width", String(size || 18));
    svg.setAttribute("height", String(size || 18));
    const use = document.createElementNS(SVG_NS, "use");
    use.setAttribute("href", "#icon-" + name);
    svg.appendChild(use);
    return svg;
  }

  function badge(content, variant, iconName) {
    const node = document.createElement("span");
    node.className = "badge badge-" + (variant || "neutral");
    if (iconName) node.appendChild(icon(iconName, 12));
    node.appendChild(document.createTextNode(String(content)));
    return node;
  }

  function labelOf(group, value) {
    const table = labels[group] || {};
    if (value === null || value === undefined || value === "") return "—";
    return table[value] || String(value);
  }

  function parseDate(iso) {
    if (!iso) return null;
    const date = new Date(iso);
    return Number.isNaN(date.getTime()) ? null : date;
  }

  function formatDateTime(iso) {
    const date = parseDate(iso);
    if (!date) return "—";
    try {
      return new Intl.DateTimeFormat("id-ID", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      }).format(date);
    } catch (error) {
      return date.toLocaleString();
    }
  }

  function formatDate(iso) {
    const date = parseDate(iso);
    if (!date) return "—";
    try {
      return new Intl.DateTimeFormat("id-ID", {
        day: "2-digit",
        month: "short",
        year: "numeric",
      }).format(date);
    } catch (error) {
      return date.toLocaleDateString();
    }
  }

  function buildUrl(path, query) {
    const url = new URL(path, window.location.origin);
    if (query) {
      Object.keys(query).forEach((key) => {
        const value = query[key];
        if (value !== undefined && value !== null && value !== "") {
          url.searchParams.set(key, String(value));
        }
      });
    }
    return url.pathname + url.search;
  }

  async function readJson(response) {
    try {
      return await response.json();
    } catch (error) {
      return null;
    }
  }

  async function getSession(force) {
    if (!force && state.session) return state.session;
    let response;
    try {
      response = await fetch("/api/session", {
        method: "GET",
        credentials: "same-origin",
        cache: "no-store",
        headers: { Accept: "application/json" },
      });
    } catch (error) {
      throw new ApiError(
        0,
        "network_error",
        "Tidak dapat terhubung ke server lokal. Pastikan WiFi Guardian masih berjalan."
      );
    }
    const payload = await readJson(response);
    if (!response.ok || !payload || !payload.data) {
      const err = (payload && payload.error) || {};
      throw new ApiError(
        response.status,
        err.code || "session_failed",
        err.message || "Sesi lokal tidak dapat dimuat.",
        err.fields
      );
    }
    state.session = payload.data;
    return state.session;
  }

  async function api(method, path, options) {
    const opts = options || {};
    const upper = String(method || "GET").toUpperCase();
    const unsafe = !["GET", "HEAD", "OPTIONS"].includes(upper);
    let attempt = 0;

    while (true) {
      const headers = Object.assign({ Accept: "application/json" }, opts.headers || {});
      if (unsafe) {
        const session = await getSession(attempt > 0);
        headers["X-CSRF-Token"] = session.csrf_token;
      }
      const init = {
        method: upper,
        headers,
        credentials: "same-origin",
        cache: "no-store",
      };
      if (opts.body !== undefined) {
        headers["Content-Type"] = "application/json";
        init.body = JSON.stringify(opts.body);
      }
      if (opts.signal) init.signal = opts.signal;

      let response;
      try {
        response = await fetch(buildUrl(path, opts.query), init);
      } catch (error) {
        if (error && error.name === "AbortError") throw error;
        throw new ApiError(
          0,
          "network_error",
          "Tidak dapat terhubung ke server lokal. Pastikan WiFi Guardian masih berjalan."
        );
      }

      const payload = await readJson(response);
      if (response.ok) return payload || {};

      const err = (payload && payload.error) || {};
      const apiError = new ApiError(
        response.status,
        err.code || "request_failed",
        err.message || "Permintaan gagal diproses (HTTP " + response.status + ").",
        err.fields || {}
      );

      if (response.status === 400 && apiError.code === "csrf_failed" && attempt === 0) {
        attempt = 1;
        continue;
      }
      throw apiError;
    }
  }

  function applyModeBadge(modeState) {
    qsa("[data-mode-badge]").forEach((node) => {
      node.textContent = "Mode " + modeState.mode;
    });
    const pill = qs("#topbar-mode-button");
    if (pill) {
      pill.classList.remove("mode-theme-a", "mode-theme-b", "mode-theme-c");
      pill.classList.add("mode-theme-" + String(modeState.mode).toLowerCase());
      pill.setAttribute("title", modeState.title + " — klik untuk mengubah mode");
      pill.setAttribute("aria-label", modeState.title + ". Klik untuk mengubah mode keselamatan.");
    }
  }

  function applyModeBanner(banner, modeState) {
    if (!banner || !modeState) return;
    banner.classList.remove("mode-theme-a", "mode-theme-b", "mode-theme-c");
    banner.classList.add("mode-theme-" + String(modeState.mode).toLowerCase());
  }

  const PERMISSION_META = [
    { key: "can_inspect_network", label: "Inspeksi jaringan", icon: "network" },
    { key: "can_run_monitoring", label: "Pemantauan jaringan", icon: "activity" },
    { key: "can_open_isolated_lab", label: "Lab simulasi terisolasi", icon: "shield" },
  ];

  function renderPermissionChips(container, permissions) {
    if (!container) return;
    clear(container);
    const perms = permissions || {};
    PERMISSION_META.forEach((meta) => {
      const allowed = !!perms[meta.key];
      const chip = document.createElement("span");
      chip.className = "chip " + (allowed ? "chip-ok" : "chip-off");
      chip.appendChild(icon(allowed ? "check" : "lock", 13));
      chip.appendChild(
        document.createTextNode(meta.label + ": " + (allowed ? "Diizinkan" : "Tidak"))
      );
      container.appendChild(chip);
    });
  }

  function errorBlock(message) {
    const block = document.createElement("div");
    block.className = "error-block";
    block.appendChild(icon("alert", 17));
    block.appendChild(text("span", "", message || "Data tidak dapat dimuat."));
    return block;
  }

  function showEventDetail(event) {
    if (!event) return;
    const rows = [
      { label: "ID Peristiwa", value: event.id !== undefined && event.id !== null ? "#" + event.id : "—" },
      { label: "Jenis", value: labelOf("eventType", event.event_type) },
      { label: "Tingkat keparahan", value: labelOf("severity", event.severity) },
      { label: "Sumber", value: labelOf("eventSource", event.source) },
      {
        label: "Status tinjauan",
        value: event.acknowledged ? "Sudah diketahui" : "Belum diketahui",
      },
      { label: "Diketahui pada", value: formatDateTime(event.acknowledged_at) },
      { label: "Waktu dibuat", value: formatDateTime(event.created_at) },
      {
        label: "Perangkat terkait",
        value:
          event.related_device_id !== undefined && event.related_device_id !== null
            ? "#" + event.related_device_id
            : "—",
      },
      { label: "Judul", value: event.title || "—", full: true },
      { label: "Pesan", value: event.message || "—", full: true },
    ];
    let pre = "{}";
    try {
      pre = JSON.stringify(event.metadata || {}, null, 2);
    } catch (error) {
      pre = "{}";
    }
    showDetail({
      eyebrow: "Peristiwa",
      title: event.title || "Detail Peristiwa",
      subtitle: event.id !== undefined && event.id !== null ? "Peristiwa #" + event.id : "",
      rows: rows,
      preLabel: "Metadata",
      pre: pre,
    });
  }

  let modePromise = null;

  async function getModeState(force) {
    if (!force && state.modeState) return state.modeState;
    if (!force && modePromise) return modePromise;
    const request = api("GET", "/api/mode")
      .then((payload) => {
        state.modeState = payload.data;
        applyModeBadge(state.modeState);
        return state.modeState;
      })
      .finally(() => {
        if (modePromise === request) modePromise = null;
      });
    modePromise = request;
    return request;
  }

  /* ------------------------------------------------------------------ */
  /* Toast & flash                                                       */
  /* ------------------------------------------------------------------ */

  const TOAST_ICON = {
    success: "check",
    danger: "alert",
    warning: "alert",
    info: "info",
  };

  function removeToast(element) {
    if (!element || !element.parentNode) return;
    element.classList.add("is-leaving");
    window.setTimeout(() => {
      if (element.parentNode) element.parentNode.removeChild(element);
    }, 200);
  }

  function toast(message, type, timeout) {
    const region = qs("#toast-region");
    if (!region) return;
    const kind = ["success", "danger", "warning", "info"].includes(type) ? type : "info";
    const element = document.createElement("div");
    element.className = "toast toast-" + kind;
    element.setAttribute("role", kind === "danger" ? "alert" : "status");
    element.appendChild(icon(TOAST_ICON[kind], 17));
    element.appendChild(text("div", "toast-content", message));

    const close = text("button", "toast-close");
    close.type = "button";
    close.setAttribute("aria-label", "Tutup notifikasi");
    close.appendChild(icon("x", 13));
    close.addEventListener("click", () => removeToast(element));
    element.appendChild(close);

    region.appendChild(element);
    window.setTimeout(() => removeToast(element), timeout || (kind === "danger" ? 6500 : 4600));
  }

  function flash(message, type) {
    try {
      window.sessionStorage.setItem(
        FLASH_KEY,
        JSON.stringify({ message: message, type: type || "success" })
      );
    } catch (error) {
      /* sessionStorage dapat dinonaktifkan; lewati dengan aman */
    }
  }

  function consumeFlash() {
    try {
      const raw = window.sessionStorage.getItem(FLASH_KEY);
      if (!raw) return;
      window.sessionStorage.removeItem(FLASH_KEY);
      const parsed = JSON.parse(raw);
      if (parsed && parsed.message) {
        window.setTimeout(() => toast(parsed.message, parsed.type || "success"), 80);
      }
    } catch (error) {
      /* abaikan data flash yang rusak */
    }
  }

  /* ------------------------------------------------------------------ */
  /* Sidebar & tombol topbar                                             */
  /* ------------------------------------------------------------------ */

  function initSidebar() {
    const body = document.body;
    const sidebar = qs("#sidebar");
    if (!sidebar) return;
    const toggle = qs("#sidebar-toggle");
    const backdrop = qs("#sidebar-backdrop");
    const closeBtn = qs("#sidebar-close");

    function setOpen(open) {
      body.classList.toggle("sidebar-open", open);
      if (toggle) toggle.setAttribute("aria-expanded", open ? "true" : "false");
      if (backdrop) backdrop.hidden = !open;
    }

    if (toggle) {
      toggle.addEventListener("click", () => setOpen(!body.classList.contains("sidebar-open")));
    }
    if (backdrop) backdrop.addEventListener("click", () => setOpen(false));
    if (closeBtn) closeBtn.addEventListener("click", () => setOpen(false));
    qsa(".sidebar .nav-link").forEach((link) => {
      link.addEventListener("click", () => setOpen(false));
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && body.classList.contains("sidebar-open")) setOpen(false);
    });
  }

  /* ------------------------------------------------------------------ */
  /* Dialog ubah mode                                                    */
  /* ------------------------------------------------------------------ */

  function initModeDialog() {
    const dialog = qs("#mode-dialog");
    if (!dialog) return;
    const form = qs("#mode-form", dialog);
    const confirmWrap = qs("#mode-confirm-wrap", dialog);
    const confirmInput = qs("#mode-confirm-input", dialog);
    const confirmPhrase = qs("#mode-confirm-phrase", dialog);
    const confirmError = qs("#mode-confirm-error", dialog);
    const dialogError = qs("#mode-dialog-error", dialog);
    const submitBtn = qs("#mode-submit", dialog);
    const options = qsa(".mode-option", dialog);

    function selectedOption() {
      const checked = qs('input[name="mode"]:checked', dialog);
      return checked ? checked.closest(".mode-option") : null;
    }

    function syncSelection() {
      options.forEach((opt) => {
        const input = qs("input", opt);
        opt.classList.toggle("is-selected", !!(input && input.checked));
      });
      const opt = selectedOption();
      const needs = !!(opt && opt.dataset.requiresConfirmation === "true");
      confirmWrap.hidden = !needs;
      if (needs) {
        confirmPhrase.textContent = opt.dataset.phrase || "";
      } else {
        confirmInput.value = "";
      }
      confirmError.textContent = "";
      dialogError.hidden = true;
      dialogError.textContent = "";
    }

    async function openDialog(preselect) {
      let mode = preselect || null;
      try {
        const data = await getModeState();
        if (!mode) mode = data.mode;
      } catch (error) {
        dialogError.textContent = error.message || "Mode saat ini tidak dapat dimuat.";
        dialogError.hidden = false;
      }
      options.forEach((opt) => {
        const input = qs("input", opt);
        if (input) input.checked = opt.dataset.modeOption === mode;
      });
      confirmInput.value = "";
      confirmError.textContent = "";
      dialogError.hidden = true;
      dialogError.textContent = "";
      const opt = selectedOption();
      const needs = !!(opt && opt.dataset.requiresConfirmation === "true");
      confirmWrap.hidden = !needs;
      if (needs) confirmPhrase.textContent = opt.dataset.phrase || "";
      options.forEach((item) => {
        const input = qs("input", item);
        item.classList.toggle("is-selected", !!(input && input.checked));
      });
      if (dialog.open) dialog.close();
      if (typeof dialog.showModal === "function") dialog.showModal();
      else dialog.setAttribute("open", "");
      window.setTimeout(() => {
        if (needs) confirmInput.focus();
      }, 30);
    }

    // Delegasi agar tombol yang dirender belakangan (misalnya state terkunci
    // topologi) tetap membuka dialog mode tanpa pemasangan ulang listener.
    document.addEventListener("click", (event) => {
      const target = event.target instanceof Element
        ? event.target.closest("[data-open-mode-dialog]")
        : null;
      if (!target) return;
      event.preventDefault();
      openDialog(target.dataset.preselectMode || null);
    });

    options.forEach((opt) => {
      const input = qs("input", opt);
      if (input) input.addEventListener("change", syncSelection);
    });

    qsa("[data-close-dialog]", dialog).forEach((button) => {
      button.addEventListener("click", () => dialog.close());
    });

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const opt = selectedOption();
      dialogError.hidden = true;
      dialogError.textContent = "";
      confirmError.textContent = "";
      if (!opt) {
        dialogError.textContent = "Pilih salah satu mode terlebih dahulu.";
        dialogError.hidden = false;
        return;
      }
      const mode = opt.dataset.modeOption;
      const needs = opt.dataset.requiresConfirmation === "true";
      const payload = { mode: mode };
      if (needs) payload.confirmation = confirmInput.value;

      submitBtn.disabled = true;
      const previousLabel = submitBtn.textContent;
      submitBtn.textContent = "Menerapkan…";
      try {
        const result = await api("POST", "/api/mode", { body: payload });
        state.modeState = result.data;
        applyModeBadge(state.modeState);
        dialog.close();
        flash("Mode berhasil diubah ke " + result.data.title + ".", "success");
        window.location.reload();
      } catch (error) {
        if (
          error instanceof ApiError &&
          error.fields &&
          (error.fields.confirmation || error.code === "mode_confirmation_required")
        ) {
          confirmError.textContent =
            error.fields.confirmation || error.message || "Frasa konfirmasi tidak sesuai.";
          if (needs) confirmInput.focus();
        } else {
          dialogError.textContent = error.message || "Mode tidak dapat diubah.";
          dialogError.hidden = false;
        }
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = previousLabel;
      }
    });
  }

  /* ------------------------------------------------------------------ */
  /* Dialog konfirmasi                                                   */
  /* ------------------------------------------------------------------ */

  let confirmResolver = null;

  function initConfirmDialog() {
    const dialog = qs("#confirm-dialog");
    if (!dialog) return;
    const accept = qs("#confirm-accept", dialog);

    function settle(result) {
      if (confirmResolver) {
        const resolver = confirmResolver;
        confirmResolver = null;
        resolver(result);
      }
      if (dialog.open) dialog.close();
    }

    qsa("[data-confirm-cancel]", dialog).forEach((button) => {
      button.addEventListener("click", () => settle(false));
    });
    accept.addEventListener("click", () => settle(true));
    dialog.addEventListener("cancel", (event) => {
      event.preventDefault();
      settle(false);
    });
    dialog.addEventListener("close", () => {
      if (confirmResolver) {
        const resolver = confirmResolver;
        confirmResolver = null;
        resolver(false);
      }
    });
  }

  function confirmAction(options) {
    const opts = options || {};
    const dialog = qs("#confirm-dialog");
    if (!dialog || typeof dialog.showModal !== "function") {
      return Promise.resolve(window.confirm(opts.message || "Lanjutkan tindakan ini?"));
    }
    if (confirmResolver) {
      const previous = confirmResolver;
      confirmResolver = null;
      previous(false);
    }
    if (dialog.open) dialog.close();
    qs("#confirm-title", dialog).textContent = opts.title || "Konfirmasi tindakan";
    qs("#confirm-message", dialog).textContent =
      opts.message || "Apakah Anda yakin ingin melanjutkan tindakan ini?";
    const accept = qs("#confirm-accept", dialog);
    accept.textContent = opts.confirmLabel || "Lanjutkan";
    accept.className = "btn " + (opts.danger === false ? "btn-primary" : "btn-danger");
    return new Promise((resolve) => {
      confirmResolver = resolve;
      dialog.showModal();
    });
  }

  /* ------------------------------------------------------------------ */
  /* Dialog detail                                                       */
  /* ------------------------------------------------------------------ */

  function initDetailDialog() {
    const dialog = qs("#detail-dialog");
    if (!dialog) return;
    qsa("[data-detail-close]", dialog).forEach((button) => {
      button.addEventListener("click", () => dialog.close());
    });
  }

  function showDetail(options) {
    const opts = options || {};
    const dialog = qs("#detail-dialog");
    if (!dialog) return;
    qs("#detail-title", dialog).textContent = opts.title || "Detail";
    qs("#detail-eyebrow", dialog).textContent = opts.eyebrow || "Detail";
    const subtitle = qs("#detail-subtitle", dialog);
    if (opts.subtitle) {
      subtitle.textContent = opts.subtitle;
      subtitle.hidden = false;
    } else {
      subtitle.textContent = "";
      subtitle.hidden = true;
    }
    const body = clear(qs("#detail-body", dialog));

    if (Array.isArray(opts.rows) && opts.rows.length) {
      const list = document.createElement("div");
      list.className = "detail-list";
      opts.rows.forEach((row) => {
        const item = document.createElement("div");
        if (row.full) item.classList.add("detail-full");
        item.appendChild(text("span", "detail-label", row.label || ""));
        const value = text("span", "detail-value");
        if (row.node) value.appendChild(row.node);
        else if (row.value === undefined || row.value === null || row.value === "") {
          value.textContent = "—";
        } else {
          value.textContent = String(row.value);
        }
        item.appendChild(value);
        list.appendChild(item);
      });
      body.appendChild(list);
    }
    if (opts.preLabel) body.appendChild(text("h3", "detail-section-title", opts.preLabel));
    if (opts.pre !== undefined) {
      body.appendChild(text("pre", "detail-pre", opts.pre));
    }
    if (dialog.open) dialog.close();
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.setAttribute("open", "");
  }

  /* ------------------------------------------------------------------ */
  /* Grafik Chart.js                                                     */
  /* ------------------------------------------------------------------ */

  const chartRegistry = new Map();

  function initChartDefaults() {
    if (!window.Chart) return;
    window.Chart.defaults.color = "#6d665a";
    window.Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
    window.Chart.defaults.borderColor = "rgba(23, 22, 20, 0.1)";
    if (window.Chart.defaults.plugins && window.Chart.defaults.plugins.legend) {
      window.Chart.defaults.plugins.legend.labels.usePointStyle = true;
      window.Chart.defaults.plugins.legend.labels.boxWidth = 8;
      window.Chart.defaults.plugins.legend.labels.boxHeight = 8;
      window.Chart.defaults.plugins.legend.labels.padding = 14;
      window.Chart.defaults.plugins.legend.labels.color = "#2d2a25";
    }
    if (window.Chart.defaults.plugins && window.Chart.defaults.plugins.tooltip) {
      window.Chart.defaults.plugins.tooltip.backgroundColor = "rgba(23, 22, 20, 0.96)";
      window.Chart.defaults.plugins.tooltip.borderColor = "rgba(242, 238, 227, 0.28)";
      window.Chart.defaults.plugins.tooltip.borderWidth = 1;
      window.Chart.defaults.plugins.tooltip.padding = 10;
      window.Chart.defaults.plugins.tooltip.titleColor = "#faf7ef";
      window.Chart.defaults.plugins.tooltip.bodyColor = "#f2eee3";
    }
  }

  function renderChart(canvasId, config) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || !window.Chart) return null;
    if (chartRegistry.has(canvasId)) {
      try {
        chartRegistry.get(canvasId).destroy();
      } catch (error) {
        /* abaikan grafik lama yang sudah tidak valid */
      }
      chartRegistry.delete(canvasId);
    }
    const chart = new window.Chart(canvas.getContext("2d"), config);
    chartRegistry.set(canvasId, chart);
    return chart;
  }

  function destroyChart(canvasId) {
    if (chartRegistry.has(canvasId)) {
      try {
        chartRegistry.get(canvasId).destroy();
      } catch (error) {
        /* abaikan */
      }
      chartRegistry.delete(canvasId);
    }
  }

  /* ------------------------------------------------------------------ */
  /* Inisialisasi                                                        */
  /* ------------------------------------------------------------------ */

  document.addEventListener("click", (event) => {
    if (event.target && event.target.tagName === "DIALOG") {
      const dialog = event.target;
      if (dialog.id === "confirm-dialog") {
        /* biarkan event close menangani pembatalan */
        dialog.close();
      } else if (dialog.open) {
        dialog.close();
      }
    }
  });

  function init() {
    initSidebar();
    initModeDialog();
    initConfirmDialog();
    initDetailDialog();
    initChartDefaults();
    const refresh = qs("#refresh-page");
    if (refresh) refresh.addEventListener("click", () => window.location.reload());
    consumeFlash();
    getModeState().catch(() => {
      qsa("[data-mode-badge]").forEach((node) => {
        node.textContent = "Mode tidak tersedia";
      });
    });
    getSession().catch(() => {
      /* halaman tetap tampil; permintaan berikutnya akan mencoba lagi */
    });
  }

  window.WG = {
    api: api,
    ApiError: ApiError,
    getSession: getSession,
    getModeState: getModeState,
    state: state,
    labels: labels,
    labelOf: labelOf,
    formatDate: formatDate,
    formatDateTime: formatDateTime,
    applyModeBanner: applyModeBanner,
    renderPermissionChips: renderPermissionChips,
    showEventDetail: showEventDetail,
    errorBlock: errorBlock,
    toast: toast,
    flash: flash,
    confirm: confirmAction,
    showDetail: showDetail,
    icon: icon,
    badge: badge,
    text: text,
    clear: clear,
    qs: qs,
    qsa: qsa,
    renderChart: renderChart,
    destroyChart: destroyChart,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();

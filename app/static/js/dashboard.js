/* WiFi Guardian — halaman Dashboard.
   Seluruh statistik dan grafik dibangun dari respons API lokal. */
(function () {
  "use strict";

  const WG = window.WG;
  if (!WG) return;

  const SEVERITY_ORDER = ["info", "warning", "critical"];

  function byId(id) {
    return document.getElementById(id);
  }

  function setText(id, value) {
    const node = byId(id);
    if (node) node.textContent = String(value);
  }

  function makeChip(text, iconName, modifier) {
    const chip = document.createElement("span");
    chip.className = "chip" + (modifier ? " " + modifier : "");
    if (iconName) chip.appendChild(WG.icon(iconName, 13));
    chip.appendChild(document.createTextNode(String(text)));
    return chip;
  }

  function renderModeBanner(mode) {
    const banner = byId("mode-banner");
    WG.applyModeBanner(banner, mode);
    setText("mode-banner-title", mode.title);
    setText("mode-banner-summary", mode.summary);

    const chips = byId("mode-banner-chips");
    if (!chips) return;
    WG.clear(chips);
    chips.appendChild(
      makeChip(
        "Akses jaringan: " + mode.network_access,
        "wifi",
        mode.permissions && mode.permissions.can_inspect_network ? "chip-ok" : "chip-off"
      )
    );
    if (mode.requires_confirmation) {
      chips.appendChild(
        makeChip("Frasa konfirmasi: " + mode.confirmation_phrase, "lock")
      );
    } else {
      chips.appendChild(makeChip("Tanpa frasa konfirmasi", "check", "chip-ok"));
    }
    if (mode.confirmed_at) {
      chips.appendChild(
        makeChip("Dikonfirmasi " + WG.formatDateTime(mode.confirmed_at), "clock")
      );
    }
  }

  function renderRecentEvents(events) {
    const container = byId("dashboard-events");
    if (!container) return;
    WG.clear(container);

    if (!events.length) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      const iconBox = document.createElement("div");
      iconBox.className = "empty-icon";
      iconBox.appendChild(WG.icon("bell", 24));
      empty.appendChild(iconBox);
      empty.appendChild(WG.text("h3", "", "Belum ada peristiwa"));
      empty.appendChild(
        WG.text(
          "p",
          "",
          "Peristiwa akan tercatat otomatis saat mode, cakupan subnet, perangkat, atau laporan berubah."
        )
      );
      container.appendChild(empty);
      return;
    }

    events.forEach((event) => {
      const severity = SEVERITY_ORDER.includes(event.severity) ? event.severity : "info";
      const row = document.createElement("div");
      row.className = "event-mini-row";

      const sev = document.createElement("span");
      sev.className = "event-severity event-severity-" + severity;
      sev.appendChild(WG.icon(severity === "info" ? "info" : "alert", 16));
      row.appendChild(sev);

      const main = document.createElement("div");
      main.className = "event-mini-main";
      const title = document.createElement("div");
      title.className = "event-mini-title";
      title.appendChild(WG.text("span", "", event.title || "Peristiwa"));
      title.appendChild(
        WG.badge(
          WG.labelOf("severity", event.severity),
          severity === "critical" ? "danger" : severity === "warning" ? "warning" : "info"
        )
      );
      if (!event.acknowledged) {
        title.appendChild(WG.badge("Belum diketahui", "warning"));
      }
      main.appendChild(title);
      main.appendChild(
        WG.text("div", "event-mini-message", event.message || "—")
      );
      row.appendChild(main);

      const side = document.createElement("div");
      side.className = "event-mini-side";
      side.appendChild(
        WG.text("span", "", WG.formatDateTime(event.created_at))
      );
      const detailBtn = document.createElement("button");
      detailBtn.type = "button";
      detailBtn.className = "btn btn-ghost btn-sm";
      detailBtn.textContent = "Detail";
      detailBtn.addEventListener("click", () => WG.showEventDetail(event));
      side.appendChild(detailBtn);
      row.appendChild(side);

      container.appendChild(row);
    });
  }

  function renderSeverityChart(events, totalEvents) {
    const canvas = byId("chart-severity");
    const empty = byId("chart-severity-empty");
    if (!canvas || !empty) return;

    const counts = { info: 0, warning: 0, critical: 0 };
    events.forEach((event) => {
      if (Object.prototype.hasOwnProperty.call(counts, event.severity)) {
        counts[event.severity] += 1;
      }
    });
    const sum = counts.info + counts.warning + counts.critical;

    if (sum === 0) {
      WG.destroyChart("chart-severity");
      canvas.hidden = true;
      empty.hidden = false;
      setText("chart-severity-note", "Belum ada peristiwa untuk dihitung.");
      return;
    }

    canvas.hidden = false;
    empty.hidden = true;
    WG.renderChart("chart-severity", {
      type: "doughnut",
      data: {
        labels: ["Info", "Peringatan", "Kritis"],
        datasets: [
          {
            data: [counts.info, counts.warning, counts.critical],
            backgroundColor: [
              "rgba(41, 82, 140, 0.82)",
              "rgba(154, 100, 8, 0.82)",
              "rgba(165, 42, 34, 0.86)",
            ],
            borderColor: "#faf7ef",
            borderWidth: 2,
            hoverOffset: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "62%",
        plugins: {
          legend: { position: "bottom" },
          tooltip: {
            callbacks: {
              label: function (context) {
                return context.label + ": " + context.parsed + " peristiwa";
              },
            },
          },
        },
      },
    });

    const scopeNote =
      totalEvents > events.length
        ? " dari total " + totalEvents + " peristiwa"
        : "";
    setText(
      "chart-severity-note",
      "Dihitung dari " + events.length + " peristiwa terbaru" + scopeNote + "."
    );
  }

  function localDayKey(date) {
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");
    return date.getFullYear() + "-" + month + "-" + day;
  }

  function renderActivityChart(events) {
    const canvas = byId("chart-activity");
    const empty = byId("chart-activity-empty");
    const badge = byId("activity-total-badge");
    if (!canvas || !empty) return;

    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const days = [];
    for (let i = 6; i >= 0; i -= 1) {
      const day = new Date(today);
      day.setDate(today.getDate() - i);
      days.push(day);
    }

    const counts = new Map();
    days.forEach((day) => counts.set(localDayKey(day), 0));

    events.forEach((event) => {
      const created = new Date(event.created_at);
      if (Number.isNaN(created.getTime())) return;
      const key = localDayKey(created);
      if (counts.has(key)) counts.set(key, counts.get(key) + 1);
    });

    const values = days.map((day) => counts.get(localDayKey(day)));
    const sum = values.reduce((total, value) => total + value, 0);
    if (badge) badge.textContent = sum + " peristiwa";

    if (sum === 0) {
      WG.destroyChart("chart-activity");
      canvas.hidden = true;
      empty.hidden = false;
      return;
    }

    canvas.hidden = false;
    empty.hidden = true;
    let labels;
    try {
      const formatter = new Intl.DateTimeFormat("id-ID", {
        weekday: "short",
        day: "numeric",
        month: "short",
      });
      labels = days.map((day) => formatter.format(day));
    } catch (error) {
      labels = days.map((day) => localDayKey(day).slice(5));
    }

    WG.renderChart("chart-activity", {
      type: "bar",
      data: {
        labels: labels,
        datasets: [
          {
            label: "Peristiwa",
            data: values,
            backgroundColor: "rgba(226, 86, 43, 0.68)",
            hoverBackgroundColor: "rgba(226, 86, 43, 0.92)",
            borderColor: "#171614",
            borderWidth: 1,
            borderRadius: 0,
            maxBarThickness: 38,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: function (context) {
                return context.parsed.y + " peristiwa";
              },
            },
          },
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: { color: "#6d665a" },
          },
          y: {
            beginAtZero: true,
            ticks: { precision: 0, stepSize: 1, color: "#6d665a" },
            grid: { color: "rgba(23, 22, 20, 0.1)" },
          },
        },
      },
    });
  }

  async function loadEvents() {
    try {
      const payload = await WG.api("GET", "/api/events", {
        query: { limit: 200 },
      });
      const events = Array.isArray(payload.data) ? payload.data : [];
      const meta = payload.meta || {};
      const total = typeof meta.total === "number" ? meta.total : events.length;
      const unacknowledged = events.filter((event) => !event.acknowledged).length;

      setText("stat-events-total", total);
      if (total === 0) {
        setText("stat-events-sub", "Belum ada peristiwa tercatat");
      } else {
        const suffix =
          total > events.length ? " (dari " + events.length + " terbaru)" : "";
        setText(
          "stat-events-sub",
          unacknowledged + " belum diketahui" + suffix
        );
      }

      renderSeverityChart(events, total);
      renderActivityChart(events);
      renderRecentEvents(events.slice(0, 5));
    } catch (error) {
      setText("stat-events-total", "—");
      setText("stat-events-sub", "Gagal memuat peristiwa");
      const container = byId("dashboard-events");
      if (container) {
        WG.clear(container);
        container.appendChild(
          WG.errorBlock(error.message || "Peristiwa tidak dapat dimuat.")
        );
      }
      renderSeverityChart([], 0);
      renderActivityChart([]);
      setText("chart-severity-note", error.message || "Data peristiwa tidak dapat dimuat.");
    }
  }

  async function loadLearningSummary() {
    try {
      const payload = await WG.api("GET", "/api/learning/progress", {
        query: { limit: 500 },
      });
      const items = Array.isArray(payload.data) ? payload.data : [];
      const meta = payload.meta || {};
      const total = typeof meta.total === "number" ? meta.total : items.length;
      const completed = items.filter((item) => item.status === "completed").length;

      setText("stat-learning-value", completed + " / " + total);
      if (total === 0) {
        setText("stat-learning-sub", "Belum ada progres materi dicatat");
      } else {
        const suffix =
          total > items.length ? " (dari " + items.length + " terbaru)" : "";
        setText(
          "stat-learning-sub",
          completed + " selesai · " + Math.max(0, total - completed) + " berjalan" + suffix
        );
      }
    } catch (error) {
      setText("stat-learning-value", "—");
      setText("stat-learning-sub", "Gagal memuat progres belajar");
    }
  }

  async function loadReportsSummary() {
    try {
      const payload = await WG.api("GET", "/api/reports", {
        query: { limit: 1 },
      });
      const reports = Array.isArray(payload.data) ? payload.data : [];
      const meta = payload.meta || {};
      const total = typeof meta.total === "number" ? meta.total : reports.length;
      setText("stat-reports-total", total);
      if (total === 0) {
        setText("stat-reports-sub", "Belum ada metadata laporan tersimpan");
      } else {
        const latest = reports[0] && reports[0].generated_at;
        setText(
          "stat-reports-sub",
          latest
            ? "Terbaru: " + WG.formatDateTime(latest)
            : "Metadata laporan tersimpan"
        );
      }
    } catch (error) {
      setText("stat-reports-total", "—");
      setText("stat-reports-sub", "Gagal memuat metadata laporan");
    }
  }

  async function loadDevicesAndTopology() {
    const topologyBody = byId("dashboard-topology-body");
    try {
      const payload = await WG.api("GET", "/api/devices", {
        query: { limit: 500 },
      });
      const devices = Array.isArray(payload.data) ? payload.data : [];
      const meta = payload.meta || {};
      const total = typeof meta.total === "number" ? meta.total : devices.length;

      setText("stat-devices-total", total);
      if (total === 0) {
        setText("stat-devices-sub", "Belum ada perangkat terdaftar");
      } else {
        const online = devices.filter((device) => device.status === "online").length;
        const suffix =
          total > devices.length ? " (dari " + devices.length + " terbaru)" : "";
        setText(
          "stat-devices-sub",
          online + " online dari " + total + " perangkat" + suffix
        );
      }

      if (!topologyBody) return;
      if (!window.WG.renderTopology || !window.WG.renderTopologyEmpty) return;
      if (devices.length === 0) {
        WG.renderTopologyEmpty(topologyBody, {
          href: "/devices",
          message:
            "Tambahkan perangkat pada Mode B agar topologi jaringan dapat digambarkan dari data nyata.",
        });
      } else {
        WG.renderTopology(topologyBody, devices, { compact: true });
      }
    } catch (error) {
      setText("stat-devices-total", "—");
      setText("stat-devices-sub", "Gagal memuat perangkat");
      if (topologyBody) {
        WG.clear(topologyBody);
        topologyBody.appendChild(
          WG.errorBlock(error.message || "Topologi tidak dapat dimuat.")
        );
      }
    }
  }

  function renderLockedTopology(mode) {
    setText("stat-devices-total", "—");
    setText(
      "stat-devices-sub",
      mode
        ? "Hanya tersedia pada Mode B (mode aktif: " + mode.mode + ")"
        : "Perlu Mode B untuk mengakses inventaris"
    );
    const topologyBody = byId("dashboard-topology-body");
    if (!topologyBody) return;
    if (window.WG.renderTopologyLocked) {
      WG.renderTopologyLocked(topologyBody, {
        message:
          "Data topologi berasal dari inventaris perangkat yang hanya dapat diakses pada Mode B (Pertahanan Jaringan Rumah).",
      });
    } else {
      WG.clear(topologyBody);
      topologyBody.appendChild(
        WG.text("p", "text-small text-muted", "Topologi memerlukan Mode B.")
      );
    }
  }

  function updateCheck(key, stateName, detail) {
    const item = document.querySelector('.check-item[data-check="' + key + '"]');
    if (!item) return;
    item.classList.remove("is-ok", "is-warn", "is-off");
    if (stateName) item.classList.add("is-" + stateName);
    const detailNode = item.querySelector("div > span");
    if (detailNode) detailNode.textContent = detail;
  }

  function setOverallBadge(variant, label) {
    const badge = byId("security-overall-badge");
    if (!badge) return;
    badge.className = "badge badge-" + variant;
    badge.textContent = label;
  }

  async function loadNetworkSummary(mode) {
    const set = (id, value) => setText(id, value);
    if (!mode || !mode.permissions || !mode.permissions.can_inspect_network) {
      set("dash-net-connection", "Terkunci (Mode B diperlukan)");
      set("dash-net-gateway", "—");
      set("dash-net-dns", "—");
      set("dash-net-subnet", "—");
      set("dash-net-wifi", "—");
      set("dash-net-snapshot", "—");
      set("dash-net-note", "Aktifkan Mode B untuk inspeksi jaringan lokal pasif.");
      return;
    }
    try {
      const [inspRes, monRes] = await Promise.allSettled([
        WG.api("GET", "/api/network/inspection"),
        WG.api("GET", "/api/network/monitor/status"),
      ]);
      if (inspRes.status === "fulfilled") {
        const data = inspRes.value.data || {};
        const insp = data.inspection || {};
        const conn = insp.connection || {};
        const gw = insp.default_gateway || {};
        const dns = Array.isArray(insp.dns_servers) ? insp.dns_servers : [];
        const wifi = insp.wifi || {};
        const subs = Array.isArray(insp.interface_subnets) ? insp.interface_subnets : [];
        const connMap = {connected:"Terhubung", limited:"Terbatas", disconnected:"Terputus"};
        set("dash-net-connection", (connMap[conn.status] || "Tidak diketahui") + (conn.has_default_gateway ? " (gateway ada)" : " (tanpa gateway)"));
        set("dash-net-gateway", gw.gateway ? (gw.gateway + (gw.interface ? " · " + gw.interface : "")) : "Tidak terdeteksi");
        set("dash-net-dns", dns.length ? dns.map((d)=>d.address).join(", ") : "Tidak terbaca");
        set("dash-net-subnet", subs.length ? subs.map((s)=>s.subnet + " (" + s.interface + ")").join(", ") : "—");
        set("dash-net-wifi", wifi.adapter_present ? ("Terdeteksi" + (wifi.connected ? ", terhubung" : ", tidak terhubung")) : "Tidak ada adaptor Wi-Fi");
      } else {
        set("dash-net-connection", "Gagal memuat");
        set("dash-net-gateway", "—");
        set("dash-net-dns", "—");
        set("dash-net-subnet", "—");
        set("dash-net-wifi", "—");
      }
      if (monRes.status === "fulfilled") {
        const mon = monRes.value.data || {};
        const snap = mon.last_snapshot;
        set("dash-net-snapshot", snap && snap.captured_at ? (WG.formatDateTime(snap.captured_at) + (mon.monitoring_enabled ? " (aktif)" : "")) : "Belum ada snapshot");
      } else {
        set("dash-net-snapshot", "—");
      }
    } catch (error) {
      set("dash-net-connection", "Gagal memuat");
    }
  }

  async function loadSecurityChecks(mode) {
    const [scopeResult, sessionResult, settingsResult] = await Promise.allSettled([
      WG.api("GET", "/api/network/scope"),
      WG.getSession(),
      WG.api("GET", "/api/settings"),
    ]);

    let criticalCount = 0;
    let warnCount = 0;

    const hostname = window.location.hostname;
    const loopbackHosts = ["127.0.0.1", "localhost", "::1", "[::1]"];
    if (loopbackHosts.includes(hostname)) {
      updateCheck("loopback", "ok", "Terhubung melalui " + hostname + " (loopback)");
    } else {
      updateCheck("loopback", "warn", "Host " + (hostname || "tidak diketahui") + " bukan loopback");
      criticalCount += 1;
    }

    if (mode) {
      updateCheck("mode", "ok", mode.title + " aktif dan izin telah dihitung");
    } else {
      updateCheck("mode", "warn", "Status mode tidak dapat dibaca dari API");
      criticalCount += 1;
    }

    if (scopeResult.status === "fulfilled") {
      const scope = scopeResult.value.data || {};
      if (mode && mode.mode === "B") {
        if (scope.active && scope.subnet) {
          updateCheck("scope", "ok", "Subnet " + scope.subnet + " terotorisasi");
        } else {
          updateCheck("scope", "warn", "Belum ada subnet rumah yang diotorisasi");
          warnCount += 1;
        }
      } else {
        updateCheck("scope", "off", "Otorisasi subnet hanya berlaku pada Mode B");
      }
    } else {
      updateCheck("scope", "warn", "Status cakupan tidak dapat dimuat");
      warnCount += 1;
    }

    if (sessionResult.status === "fulfilled" && sessionResult.value) {
      const token = sessionResult.value.csrf_token || "";
      if (token.length >= 32) {
        updateCheck(
          "csrf",
          "ok",
          "Sesi lokal siap · token CSRF " + token.length + " karakter"
        );
      } else {
        updateCheck("csrf", "warn", "Token CSRF sesi tidak lengkap");
        criticalCount += 1;
      }
    } else {
      updateCheck("csrf", "warn", "Sesi dan token CSRF tidak dapat dimuat");
      criticalCount += 1;
    }

    // Monitoring check: gunakan status monitor aktual saat Mode B.
    if (mode && mode.mode === "B") {
      try {
        const mon = await WG.api("GET", "/api/network/monitor/status");
        const data = mon.data || {};
        const snap = data.last_snapshot;
        if (snap && snap.captured_at) {
          updateCheck("monitoring", "ok", "Snapshot pasif terakhir: " + WG.formatDateTime(snap.captured_at));
        } else {
          updateCheck("monitoring", "warn", "Belum ada snapshot monitoring pasif. Jalankan refresh di halaman Jaringan.");
          warnCount += 1;
        }
      } catch (e) {
        updateCheck("monitoring", "warn", "Status monitoring tidak dapat dimuat");
        warnCount += 1;
      }
    } else {
      updateCheck("monitoring", "off", "Monitoring pasif hanya aktif pada Mode B");
    }

    if (criticalCount > 0) {
      setOverallBadge("danger", "Perlu Tindakan");
    } else if (warnCount > 0) {
      setOverallBadge("warning", "Perlu Perhatian");
    } else {
      setOverallBadge("success", "Sesuai");
    }
  }

  async function init() {
    let mode = null;
    try {
      mode = await WG.getModeState(true);
      renderModeBanner(mode);
    } catch (error) {
      setText("mode-banner-title", "Mode tidak tersedia");
      setText(
        "mode-banner-summary",
        error.message || "Status mode tidak dapat dimuat dari server lokal."
      );
      WG.toast(error.message || "Status mode tidak dapat dimuat.", "danger");
    }

    const permissions = byId("dashboard-permissions");
    if (permissions && mode) {
      WG.renderPermissionChips(permissions, mode.permissions);
    } else if (permissions) {
      WG.clear(permissions);
      permissions.appendChild(WG.text("p", "text-small text-muted", "Izin mode tidak tersedia."));
    }

  async function loadAuditSummary() {
    const set = (id,v)=>{ const n=document.getElementById(id); if(n) n.textContent=String(v); };
    const recs = document.getElementById('dash-audit-recs');
    try {
      const res = await WG.api('GET','/api/reports/latest-audit');
      const data = res.data;
      if(!data) {
        set('dash-audit-score','Belum ada audit');
        set('dash-audit-findings','—');
        set('dash-audit-time','—');
        if(recs){ WG.clear(recs); recs.appendChild(WG.text('div','text-small text-muted','Belum ada laporan audit. Buka halaman Laporan untuk membuat audit internal.')); }
        return;
      }
      const report = data.report || {};
      const audit = data.audit || {};
      const score = (audit.score != null ? audit.score : report.overall_score);
      const grade = audit.grade || '';
      set('dash-audit-score', score != null ? (score + '/100 ' + (grade? '('+grade+')':'')) : '—');
      const summary = audit.summary || {};
      const findings = (summary.warn || 0) + (summary.fail || 0);
      set('dash-audit-findings', audit.summary ? (findings + ' (warn/fail) dari ' + (summary.total||0) + ' pemeriksaan') : '—');
      set('dash-audit-time', report.generated_at ? WG.formatDateTime(report.generated_at) : '—');
      if(recs){
        WG.clear(recs);
        const list = (audit.recommendations || []).slice(0,3);
        if(!list.length){ recs.appendChild(WG.text('div','text-small text-muted','Tidak ada rekomendasi mendesak.')); }
        list.forEach((r)=>{ const row=document.createElement('div'); row.className='event-mini-row'; const ic=document.createElement('span'); ic.className='event-severity event-severity-warning'; ic.appendChild(WG.icon('alert',16)); row.appendChild(ic); row.appendChild(WG.text('div','event-mini-message',r)); recs.appendChild(row); });
      }
    } catch(err) {
      set('dash-audit-score','Gagal memuat');
      set('dash-audit-findings','—');
      set('dash-audit-time','—');
      if(recs){ WG.clear(recs); recs.appendChild(WG.text('div','text-small text-muted','Ringkasan audit tidak dapat dimuat.')); }
    }
  }

    const tasks = [loadEvents(), loadLearningSummary(), loadReportsSummary(), loadSecurityChecks(mode), loadNetworkSummary(mode), loadAuditSummary()];
    if (mode && mode.permissions && mode.permissions.can_inspect_network) {
      tasks.push(loadDevicesAndTopology());
    } else {
      renderLockedTopology(mode);
    }
    await Promise.allSettled(tasks);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();

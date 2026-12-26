/* WiFi Guardian — halaman Inspeksi, Topologi & Cakupan Jaringan.
   Semua data dibaca pasif dari API lokal. Tidak ada pemindaian aktif. */
(function () {
  "use strict";

  const WG = window.WG;
  if (!WG) return;

  const state = {
    mode: null,
    scope: null,
    devices: [],
    inspection: null,
    monitorStatus: null,
  };

  function byId(id) {
    return document.getElementById(id);
  }

  function setText(id, value) {
    const node = byId(id);
    if (node) node.textContent = String(value);
  }

  function isModeB() {
    return Boolean(
      state.mode &&
        state.mode.permissions &&
        state.mode.permissions.can_inspect_network
    );
  }

  function clearScopeErrors() {
    setText("scope-subnet-error", "");
    setText("scope-error", "");
    setText("monitor-error", "");
    setText("inspection-error", "");
  }

  function renderPermissions() {
    // keep compatibility (element may not exist in new layout)
    const container = byId("network-permissions");
    if (!container) return;
    if (state.mode) {
      WG.renderPermissionChips(container, state.mode.permissions);
    } else {
      WG.clear(container);
      container.appendChild(
        WG.text("p", "text-small text-muted", "Izin mode tidak tersedia.")
      );
    }
  }

  function renderLockedUi(reason) {
    const modeB = isModeB();
    const lockedNote = byId("scope-locked-note");
    const form = byId("scope-form");
    const legend = byId("network-legend");
    const monitorBtn = byId("network-monitor-btn");
    const monitorBtn2 = byId("network-monitor-btn-secondary");

    if (modeB) {
      if (lockedNote) lockedNote.hidden = true;
      if (form) form.hidden = false;
      if (monitorBtn) monitorBtn.disabled = false;
      if (monitorBtn2) monitorBtn2.disabled = false;
      return;
    }

    if (lockedNote) lockedNote.hidden = false;
    if (form) form.hidden = true;
    if (legend) legend.hidden = true;
    if (monitorBtn) monitorBtn.disabled = true;
    if (monitorBtn2) monitorBtn2.disabled = true;

    const lockedMessage = byId("scope-locked-message");
    if (lockedMessage) {
      if (reason) {
        lockedMessage.textContent = reason;
      } else if (state.mode) {
        lockedMessage.textContent =
          "Mode aktif saat ini adalah " +
          state.mode.title +
          ". Inspeksi dan monitoring pasif hanya tersedia pada Mode B (Pertahanan Jaringan Rumah).";
      } else {
        lockedMessage.textContent =
          "Mode aktif tidak dapat dibaca. Inspeksi dan monitoring pasif hanya tersedia pada Mode B.";
      }
    }
  }

  function renderScope() {
    const scope = state.scope || {};
    const subnet = scope.subnet || "";
    const authorizedAt = scope.authorized_at || null;
    const active = Boolean(scope.active && subnet);
    const modeB = isModeB();

    const badge = byId("scope-status-badge");
    if (badge) {
      if (active) {
        badge.className = "badge badge-success";
        badge.textContent = "Aktif";
      } else if (subnet) {
        badge.className = "badge badge-warning";
        badge.textContent = "Tersimpan, tidak aktif";
      } else {
        badge.className = "badge badge-neutral";
        badge.textContent = modeB ? "Belum diotorisasi" : "Khusus Mode B";
      }
    }

    setText("scope-subnet-value", subnet || "Belum ada subnet terotorisasi");
    setText("network-stat-subnet", subnet || "—");
    setText(
      "scope-authorized-at",
      authorizedAt
        ? WG.formatDateTime(authorizedAt)
        : "Belum pernah diotorisasi"
    );

    if (active) {
      setText("network-stat-scope", "Aktif");
      setText("network-stat-scope-sub", "Subnet diotorisasi pada Mode B");
    } else if (subnet) {
      setText("network-stat-scope", "Tersimpan");
      setText("network-stat-scope-sub", "Tidak aktif pada mode saat ini");
    } else {
      setText("network-stat-scope", modeB ? "Belum Ada" : "Terkunci");
      setText(
        "network-stat-scope-sub",
        modeB
          ? "Belum ada subnet diotorisasi"
          : "Otorisasi hanya tersedia pada Mode B"
      );
    }

    const input = byId("scope-subnet-input");
    if (input) {
      input.placeholder = subnet || "192.168.1.0/24";
    }
    const revoke = byId("scope-revoke");
    if (revoke) {
      revoke.disabled = !subnet;
    }

    renderLockedUi();
  }

  function connectionLabel(status) {
    if (status === "connected") return "Terhubung";
    if (status === "limited") return "Terbatas";
    if (status === "disconnected") return "Terputus";
    return "Tidak diketahui";
  }

  function renderDnsList(dnsServers) {
    const container = byId("dns-list");
    if (!container) return;
    WG.clear(container);
    const list = Array.isArray(dnsServers) ? dnsServers : [];
    if (!list.length) {
      container.appendChild(WG.text("div", "table-empty", "Tidak ada server DNS yang terbaca dari /etc/resolv.conf."));
      return;
    }
    list.forEach((item) => {
      const row = document.createElement("div");
      row.className = "event-mini-row";
      const iconWrap = document.createElement("span");
      iconWrap.className = "event-severity event-severity-info";
      iconWrap.appendChild(WG.icon("info", 16));
      row.appendChild(iconWrap);
      const main = document.createElement("div");
      main.className = "event-mini-main";
      const title = document.createElement("div");
      title.className = "event-mini-title";
      title.appendChild(WG.text("span", "", item.address || "—"));
      const scope = item.scope || (item.is_private ? "lokal/privat" : "publik/global");
      title.appendChild(WG.badge(scope, item.is_private || item.is_loopback ? "info" : "neutral"));
      main.appendChild(title);
      main.appendChild(WG.text("div", "event-mini-message", item.note || "Server DNS terdeteksi."));
      row.appendChild(main);
      container.appendChild(row);
    });
  }

  function renderInterfaces(interfaces) {
    const tbody = byId("interfaces-table-body");
    if (!tbody) return;
    WG.clear(tbody);
    const list = Array.isArray(interfaces) ? interfaces : [];
    if (!list.length) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 5;
      td.className = "table-empty";
      td.textContent = "Tidak ada antarmuka yang terdeteksi.";
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    list.forEach((iface) => {
      const tr = document.createElement("tr");
      const nameTd = document.createElement("td");
      nameTd.textContent = iface.name || "—";
      tr.appendChild(nameTd);

      const statusTd = document.createElement("td");
      const status = String(iface.operstate || "unknown");
      statusTd.appendChild(WG.badge(status, iface.is_up ? "success" : "neutral"));
      tr.appendChild(statusTd);

      const ipTd = document.createElement("td");
      const ipv4 = Array.isArray(iface.ipv4) ? iface.ipv4 : [];
      if (!ipv4.length) {
        ipTd.textContent = "—";
      } else {
        ipTd.textContent = ipv4.map((a) => a.address + "/" + a.prefixlen).join(", ");
      }
      tr.appendChild(ipTd);

      const macTd = document.createElement("td");
      macTd.textContent = iface.mac || "—";
      tr.appendChild(macTd);

      const noteTd = document.createElement("td");
      const notes = [];
      if (iface.is_loopback) notes.push("loopback");
      if (iface.is_wireless) notes.push("Wi-Fi");
      if (!iface.is_loopback && !iface.is_wireless) notes.push("ethernet/virtual");
      if (ipv4.some((a) => a.is_private)) notes.push("subnet privat");
      noteTd.textContent = notes.join(", ") || "—";
      tr.appendChild(noteTd);

      tbody.appendChild(tr);
    });
  }

  function renderEduNotes(notes) {
    const container = byId("network-edu-list");
    if (!container) return;
    WG.clear(container);
    const list = Array.isArray(notes) ? notes : [];
    if (!list.length) {
      container.appendChild(WG.text("div", "table-empty", "Belum ada penjelasan."));
      return;
    }
    list.forEach((note) => {
      const row = document.createElement("div");
      row.className = "event-mini-row";
      const iconWrap = document.createElement("span");
      iconWrap.className = "event-severity event-severity-info";
      iconWrap.appendChild(WG.icon("book", 16));
      row.appendChild(iconWrap);
      const main = document.createElement("div");
      main.className = "event-mini-main";
      main.appendChild(WG.text("div", "event-mini-title", note.topic || "Informasi"));
      main.appendChild(WG.text("div", "event-mini-message", note.message || "—"));
      row.appendChild(main);
      container.appendChild(row);
    });
  }

  function renderNeighbors(items) {
    const tbody = byId("neighbors-table-body");
    const badge = byId("neighbors-badge");
    if (!tbody) return;
    WG.clear(tbody);
    const list = Array.isArray(items) ? items : [];
    if (badge) badge.textContent = list.length + " kandidat";
    if (!list.length) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 5;
      td.className = "table-empty";
      td.textContent = "Belum ada kandidat perangkat pasif dalam cakupan. Jalankan refresh monitoring pasif.";
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    list.forEach((n) => {
      const tr = document.createElement("tr");
      [n.ip || "—", n.mac || "—", n.interface || "—", n.state || "—"].forEach((v) => {
        const td = document.createElement("td");
        td.textContent = v;
        tr.appendChild(td);
      });
      const roleTd = document.createElement("td");
      const roles = [];
      if (n.is_gateway) roles.push("Gateway");
      if (n.is_self) roles.push("Perangkat ini");
      roleTd.textContent = roles.join(", ") || "Perangkat";
      tr.appendChild(roleTd);
      tbody.appendChild(tr);
    });
  }

  function renderInspection(payload) {
    const data = (payload && payload.inspection) || payload || null;
    if (!data) return;
    state.inspection = data;
    const gateway = data.default_gateway || null;
    const dns = Array.isArray(data.dns_servers) ? data.dns_servers : [];
    const connection = data.connection || {};
    const wifi = data.wifi || {};

    setText("inspection-gateway", gateway && gateway.gateway ? gateway.gateway + (gateway.interface ? " (" + gateway.interface + ")" : "") : "Tidak terdeteksi");
    setText("network-stat-gateway", gateway && gateway.gateway ? gateway.gateway : "—");
    setText("network-stat-gateway-sub", gateway && gateway.interface ? "Antarmuka: " + gateway.interface : "Tidak ada gateway default");

    const dnsLabel = dns.length ? dns.map((d) => d.address).join(", ") : "Tidak terbaca";
    setText("inspection-dns", dnsLabel);
    setText("inspection-connection", connectionLabel(connection.status) + (connection.active_interface_count ? " (" + connection.active_interface_count + " antarmuka aktif)" : ""));
    setText("network-stat-connection", connectionLabel(connection.status));
    setText("network-stat-connection-sub", connection.has_default_gateway ? "Gateway default terdeteksi" : "Gateway default tidak ditemukan");

    const wifiText = wifi.adapter_present
      ? ("Terdeteksi (" + (wifi.interfaces ? wifi.interfaces.length : 0) + " antarmuka)" + (wifi.connected ? ", terhubung" : ", tidak terhubung"))
      : "Tidak ada adaptor Wi-Fi terdeteksi";
    setText("inspection-wifi", wifiText);

    const wifiNote = byId("wifi-note");
    const wifiNoteText = byId("wifi-note-text");
    if (wifiNote && wifiNoteText) {
      wifiNote.hidden = false;
      wifiNoteText.textContent = wifi.adapter_present
        ? "Adaptor Wi-Fi terdeteksi. Aplikasi hanya membaca status lokal secara pasif (tanpa deauth/handshake capture/pemindaian aktif)."
        : "Tidak ada adaptor Wi-Fi yang terdeteksi. Ini normal pada perangkat berkabel/VM; inspeksi tetap berjalan untuk antarmuka yang tersedia.";
    }

    setText("inspection-captured-at", WG.formatDateTime(data.captured_at));
    const badge = byId("inspection-badge");
    if (badge) {
      badge.className = "badge badge-success";
      badge.textContent = "Data pasif";
    }

    renderInterfaces(data.interfaces || []);
    renderDnsList(dns);
    renderEduNotes(data.educational_notes || []);

    if (payload && payload.neighbor_summary) {
      setText("monitor-candidates", String(payload.neighbor_summary.in_scope_candidates || 0) + " kandidat dalam cakupan");
      renderNeighbors(payload.neighbor_summary.items || []);
    }
  }

  function renderMonitorStatus(data) {
    state.monitorStatus = data || null;
    if (!data) return;
    setText("monitor-enabled", data.monitoring_enabled ? "Aktif (penanda lokal)" : "Belum aktif");
    const snap = data.last_snapshot;
    setText("monitor-last-snapshot", snap && snap.captured_at ? WG.formatDateTime(snap.captured_at) : "Belum ada snapshot");
  }

  async function loadScope() {
    clearScopeErrors();
    try {
      const payload = await WG.api("GET", "/api/network/scope");
      state.scope = payload.data || { subnet: "", authorized_at: null, active: false };
      renderScope();
    } catch (error) {
      setText("network-stat-scope", "—");
      setText("network-stat-scope-sub", "Gagal memuat cakupan");
      setText("network-stat-subnet", "—");
      const badge = byId("scope-status-badge");
      if (badge) {
        badge.className = "badge badge-danger";
        badge.textContent = "Gagal memuat";
      }
      setText("scope-subnet-value", "Cakupan tidak dapat dimuat");
      setText("scope-authorized-at", "—");
      if (isModeB()) setText("scope-error", error.message || "Cakupan tidak dapat dimuat.");
      WG.toast(error.message || "Cakupan jaringan tidak dapat dimuat.", "danger");
    }
  }

  function renderDevicesTopology() {
    const body = byId("network-topology-body");
    const legend = byId("network-legend");
    if (!body) return;

    if (!state.devices.length) {
      if (legend) legend.hidden = true;
      WG.renderTopologyEmpty(body, {
        href: "/devices",
        message:
          "Belum ada perangkat pada inventaris. Jalankan Refresh Monitoring Pasif pada Mode B atau tambahkan perangkat manual.",
      });
      return;
    }

    if (legend) legend.hidden = false;
    WG.renderTopology(body, state.devices, {});
  }

  async function loadDevices() {
    const body = byId("network-topology-body");
    try {
      const payload = await WG.api("GET", "/api/devices", {
        query: { limit: 500 },
      });
      const devices = Array.isArray(payload.data) ? payload.data : [];
      const meta = payload.meta || {};
      const total = typeof meta.total === "number" ? meta.total : devices.length;
      state.devices = devices;

      setText("network-stat-devices", total);
      if (total === 0) {
        setText("network-stat-devices-sub", "Belum ada perangkat terdaftar");
      } else {
        const online = devices.filter((device) => device.status === "online").length;
        const gateways = devices.filter((device) => device.is_gateway).length;
        setText(
          "network-stat-devices-sub",
          online + " online · " + gateways + " gateway"
        );
      }
      renderDevicesTopology();
    } catch (error) {
      state.devices = [];
      setText("network-stat-devices", "—");
      setText("network-stat-devices-sub", "Gagal memuat perangkat");
      const legend = byId("network-legend");
      if (legend) legend.hidden = true;
      if (body) {
        WG.clear(body);
        body.appendChild(
          WG.errorBlock(error.message || "Topologi jaringan tidak dapat dimuat.")
        );
      }
      WG.toast(error.message || "Topologi jaringan tidak dapat dimuat.", "danger");
    }
  }

  function renderLockedTopologyAndStat(reason) {
    setText("network-stat-devices", "—");
    setText(
      "network-stat-devices-sub",
      state.mode
        ? "Hanya tersedia pada Mode B (mode aktif: " + state.mode.mode + ")"
        : "Perlu Mode B untuk mengakses inventaris"
    );
    const legend = byId("network-legend");
    if (legend) legend.hidden = true;
    const body = byId("network-topology-body");
    if (body) WG.renderTopologyLocked(body, { message: reason });
  }

  async function loadInspection() {
    const badge = byId("inspection-badge");
    try {
      const payload = await WG.api("GET", "/api/network/inspection");
      renderInspection(payload.data || {});
      if (badge) { badge.className = "badge badge-success"; badge.textContent = "Data pasif"; }
    } catch (error) {
      if (badge) { badge.className = "badge badge-danger"; badge.textContent = "Gagal"; }
      setText("inspection-error", error.message || "Inspeksi jaringan tidak dapat dimuat.");
      WG.toast(error.message || "Inspeksi jaringan tidak dapat dimuat.", "danger");
    }
  }

  async function loadMonitorStatus() {
    try {
      const payload = await WG.api("GET", "/api/network/monitor/status");
      renderMonitorStatus(payload.data || {});
    } catch (error) {
      setText("monitor-enabled", "—");
      setText("monitor-last-snapshot", "—");
    }
  }

  async function runMonitorRefresh() {
    const btn = byId("network-monitor-btn");
    const btn2 = byId("network-monitor-btn-secondary");
    if (btn) btn.disabled = true;
    if (btn2) btn2.disabled = true;
    setText("monitor-error", "");
    try {
      const payload = await WG.api("POST", "/api/network/monitor/refresh", { body: {} });
      const data = payload.data || {};
      const summary = data.summary || {};
      setText("monitor-last-changes", String(summary.changes_detected || 0) + " perubahan, " + String(summary.events_recorded || 0) + " event");
      if (data.inspection) {
        renderInspection({ inspection: data.inspection, neighbor_summary: {
          in_scope_candidates: summary.in_scope_candidates || 0,
          items: (data.inspection && data.inspection.neighbor_summary && data.inspection.neighbor_summary.items) || []
        }});
      }
      WG.toast("Refresh monitoring pasif selesai. " + (summary.in_scope_candidates || 0) + " kandidat perangkat diproses.", "success");
      await Promise.all([loadMonitorStatus(), loadScope(), loadDevices(), loadInspection()]);
    } catch (error) {
      setText("monitor-error", error.message || "Monitoring pasif gagal dijalankan.");
      WG.toast(error.message || "Monitoring pasif gagal dijalankan.", "danger");
    } finally {
      if (btn) btn.disabled = !isModeB();
      if (btn2) btn2.disabled = !isModeB();
    }
  }

  async function submitScope(event) {
    event.preventDefault();
    clearScopeErrors();

    const input = byId("scope-subnet-input");
    const checkbox = byId("scope-confirm-checkbox");
    const submit = byId("scope-submit");
    if (!input || !checkbox || !submit) return;
    const subnet = input.value.trim();
    const confirmed = checkbox.checked;

    let hasError = false;
    if (!subnet) {
      setText("scope-subnet-error", "Subnet wajib diisi dalam format CIDR, misalnya 192.168.1.0/24.");
      hasError = true;
    }
    if (!confirmed) {
      setText("scope-error", "Centang pernyataan konfirmasi bahwa subnet ini adalah jaringan rumah Anda sendiri.");
      hasError = true;
    }
    if (hasError) {
      if (!subnet) input.focus();
      return;
    }

    submit.disabled = true;
    try {
      const payload = await WG.api("PUT", "/api/network/scope", {
        body: { subnet: subnet, confirm: confirmed },
      });
      state.scope = payload.data;
      renderScope();
      input.value = "";
      checkbox.checked = false;
      WG.toast("Otorisasi subnet berhasil disimpan. Tidak ada pemindaian yang dijalankan.", "success");
    } catch (error) {
      const fields = error.fields || {};
      if (fields.subnet) setText("scope-subnet-error", String(fields.subnet));
      if (fields.confirm) setText("scope-error", String(fields.confirm));
      if (!fields.subnet && !fields.confirm) {
        setText("scope-error", error.message || "Otorisasi subnet gagal disimpan.");
      }
      WG.toast(error.message || "Otorisasi subnet gagal disimpan.", "danger");
    } finally {
      submit.disabled = false;
    }
  }

  async function revokeScope() {
    const scope = state.scope || {};
    if (!scope.subnet) {
      WG.toast("Belum ada otorisasi subnet yang dapat dicabut.", "info");
      return;
    }
    const confirmed = await WG.confirm({
      title: "Cabut Otorisasi Subnet",
      message:
        "Cabut otorisasi subnet " +
        scope.subnet +
        "? Penanda pemantauan juga akan dinonaktifkan dan pencabutan dicatat sebagai peristiwa.",
      confirmLabel: "Cabut Otorisasi",
      danger: true,
    });
    if (!confirmed) return;

    const revoke = byId("scope-revoke");
    if (revoke) revoke.disabled = true;
    try {
      const payload = await WG.api("DELETE", "/api/network/scope");
      state.scope = payload.data;
      renderScope();
      WG.toast("Otorisasi subnet berhasil dicabut.", "success");
    } catch (error) {
      WG.toast(error.message || "Otorisasi subnet gagal dicabut.", "danger");
    } finally {
      if (revoke && state.scope && state.scope.subnet) revoke.disabled = false;
    }
  }

  function renderLockedInspection() {
    setText("inspection-gateway", "—");
    setText("inspection-dns", "—");
    setText("inspection-connection", "Terkunci (Mode B diperlukan)");
    setText("inspection-wifi", "—");
    setText("inspection-captured-at", "—");
    setText("network-stat-gateway", "—");
    setText("network-stat-gateway-sub", "Perlu Mode B");
    setText("network-stat-connection", "Terkunci");
    setText("network-stat-connection-sub", "Perlu Mode B");
    const badge = byId("inspection-badge");
    if (badge) { badge.className = "badge badge-neutral"; badge.textContent = "Terkunci"; }
    renderInterfaces([]);
    renderDnsList([]);
    renderNeighbors([]);
    renderEduNotes([
      { topic: "Mode B diperlukan", message: "Inspeksi jaringan lokal pasif hanya tersedia pada Mode B (Pertahanan Jaringan Rumah) untuk jaringan yang Anda otorisasi." },
      { topic: "Batas keselamatan", message: "Aplikasi tidak melakukan pemindaian aktif, packet capture, ARP spoofing, deauth, atau perubahan konfigurasi jaringan." }
    ]);
    const tbody = byId("interfaces-table-body");
    if (tbody) { WG.clear(tbody); const tr=document.createElement("tr"); const td=document.createElement("td"); td.colSpan=5; td.className="table-empty"; td.textContent="Tersedia pada Mode B."; tr.appendChild(td); tbody.appendChild(tr); }
  }

  async function refreshAll() {
    renderPermissions();
    renderLockedUi();
    await loadScope();
    if (isModeB()) {
      await Promise.all([loadInspection(), loadMonitorStatus(), loadDevices()]);
    } else {
      renderLockedInspection();
      renderLockedTopologyAndStat(
        state.mode
          ? "Data topologi berasal dari inventaris perangkat yang hanya dapat diakses pada Mode B (Pertahanan Jaringan Rumah)."
          : "Status mode tidak tersedia; topologi memerlukan Mode B."
      );
    }
  }

  function bindEvents() {
    const form = byId("scope-form");
    if (form) form.addEventListener("submit", submitScope);
    const revoke = byId("scope-revoke");
    if (revoke) revoke.addEventListener("click", revokeScope);
    const refresh = byId("network-refresh-btn");
    if (refresh) refresh.addEventListener("click", refreshAll);
    const monitorBtn = byId("network-monitor-btn");
    if (monitorBtn) monitorBtn.addEventListener("click", runMonitorRefresh);
    const monitorBtn2 = byId("network-monitor-btn-secondary");
    if (monitorBtn2) monitorBtn2.addEventListener("click", runMonitorRefresh);
  }

  async function boot() {
    bindEvents();
    try {
      state.mode = await WG.getModeState(true);
    } catch (error) {
      state.mode = null;
      WG.toast(error.message || "Status mode tidak dapat dimuat.", "danger");
    }
    renderPermissions();
    renderLockedUi();
    if (!isModeB()) {
      renderLockedInspection();
      renderLockedTopologyAndStat(
        state.mode
          ? "Data topologi berasal dari inventaris perangkat yang hanya dapat diakses pada Mode B (Pertahanan Jaringan Rumah)."
          : "Status mode tidak tersedia; topologi memerlukan Mode B."
      );
    }
    await loadScope();
    if (isModeB()) {
      await Promise.all([loadInspection(), loadMonitorStatus(), loadDevices()]);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();

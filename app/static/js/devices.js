/* WiFi Guardian — halaman Inventaris Perangkat (khusus Mode B). */
(function () {
  "use strict";

  const WG = window.WG;
  if (!WG) return;

  const state = {
    mode: null,
    limit: 10,
    offset: 0,
    total: 0,
    items: [],
    listRequestId: 0,
  };

  function byId(id) {
    return document.getElementById(id);
  }

  function setText(id, value) {
    const node = byId(id);
    if (node) node.textContent = String(value);
  }

  function deviceName(device) {
    return (
      device.label ||
      device.hostname ||
      device.ip ||
      device.mac ||
      device.device_key ||
      "Perangkat"
    );
  }

  function statusVariant(status) {
    if (status === "online") return "success";
    if (status === "offline") return "warning";
    return "neutral";
  }

  /* ------------------------------------------------------------------ */
  /* Mode terkunci / terbuka                                             */
  /* ------------------------------------------------------------------ */

  function showLocked(mode, reason) {
    byId("devices-locked").hidden = false;
    byId("devices-content").hidden = true;
    byId("device-add-btn").hidden = true;

    if (reason) {
      const message = byId("devices-locked-message");
      if (message) {
        message.textContent = reason;
      }
      return;
    }
    if (mode) {
      const message = byId("devices-locked-message");
      if (message) {
        WG.clear(message);
        message.appendChild(
          document.createTextNode(
            "Mode aktif saat ini adalah " +
              mode.title +
              ". Inventaris perangkat hanya dapat dikelola pada Mode B (Pertahanan Jaringan Rumah). Beralihlah ke Mode B dan ketik frasa "
          )
        );
        message.appendChild(WG.text("code", "", "SAYA MENGERTI"));
        message.appendChild(
          document.createTextNode(
            " untuk mengelola perangkat pada jaringan rumah Anda sendiri."
          )
        );
      }
    }
  }

  function showUnlocked() {
    byId("devices-locked").hidden = true;
    byId("devices-content").hidden = false;
    byId("device-add-btn").hidden = false;
  }

  /* ------------------------------------------------------------------ */
  /* Statistik                                                           */
  /* ------------------------------------------------------------------ */

  async function loadStats() {
    try {
      const payload = await WG.api("GET", "/api/devices", {
        query: { limit: 500 },
      });
      const devices = Array.isArray(payload.data) ? payload.data : [];
      const meta = payload.meta || {};
      const total = typeof meta.total === "number" ? meta.total : devices.length;
      const online = devices.filter((device) => device.status === "online").length;
      const offline = devices.filter((device) => device.status === "offline").length;
      const gateway = devices.filter((device) => device.is_gateway).length;

      setText("device-stat-total", total);
      setText("device-stat-online", online);
      setText("device-stat-offline", offline);
      setText("device-stat-gateway", gateway);
    } catch (error) {
      ["device-stat-total", "device-stat-online", "device-stat-offline", "device-stat-gateway"].forEach(
        (id) => setText(id, "—")
      );
    }
  }

  /* ------------------------------------------------------------------ */
  /* Daftar perangkat                                                    */
  /* ------------------------------------------------------------------ */

  function currentFilters() {
    return {
      status: byId("device-filter-status").value,
      device_type: byId("device-filter-type").value,
    };
  }

  function showTableLoading() {
    const tbody = byId("devices-table-body");
    WG.clear(tbody);
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 8;
    const loading = document.createElement("div");
    loading.className = "loading-block";
    loading.appendChild(WG.text("span", "skeleton skeleton-text", "Memuat perangkat…"));
    cell.appendChild(loading);
    row.appendChild(cell);
    tbody.appendChild(row);
    byId("devices-table-wrap").hidden = false;
    byId("devices-empty").hidden = true;
  }

  function setPagination(total) {
    const offset = state.offset;
    const count = state.items.length;
    const pagination = byId("devices-pagination");
    if (total === 0) {
      pagination.hidden = true;
      return;
    }
    pagination.hidden = false;
    const start = offset + 1;
    const end = offset + count;
    setText(
      "devices-page-info",
      "Menampilkan " + start + "–" + end + " dari " + total + " perangkat"
    );
    byId("devices-prev").disabled = offset <= 0;
    byId("devices-next").disabled = offset + state.limit >= total;
  }

  function renderEmpty(total, filters) {
    const hasFilters = Boolean(filters.status || filters.device_type);
    const empty = byId("devices-empty");
    const wrap = byId("devices-table-wrap");
    const pagination = byId("devices-pagination");
    if (total > 0) {
      empty.hidden = true;
      wrap.hidden = false;
      return;
    }
    wrap.hidden = true;
    pagination.hidden = true;
    empty.hidden = false;
    const title = empty.querySelector("h3");
    if (title) {
      title.textContent = hasFilters
        ? "Tidak ada perangkat yang cocok"
        : "Belum ada perangkat";
    }
    setText(
      "devices-empty-text",
      hasFilters
        ? "Tidak ada perangkat yang cocok dengan filter status atau jenis yang dipilih. Gunakan Reset Filter untuk melihat semua perangkat."
        : "Tambahkan perangkat pertama pada jaringan rumah Anda untuk mulai membangun inventaris."
    );
    const addBtn = byId("devices-empty-add");
    if (addBtn) addBtn.hidden = hasFilters;
  }

  function actionButton(label, iconName, className, handler) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "btn btn-sm " + className;
    button.appendChild(WG.icon(iconName, 14));
    button.appendChild(document.createTextNode(label));
    button.addEventListener("click", handler);
    return button;
  }

  function renderRows(items) {
    const tbody = byId("devices-table-body");
    WG.clear(tbody);

    items.forEach((device) => {
      const row = document.createElement("tr");

      // Perangkat
      const nameCell = document.createElement("td");
      const stack = document.createElement("div");
      stack.className = "cell-stack";
      const nameRow = document.createElement("div");
      nameRow.className = "device-name-row";
      nameRow.appendChild(WG.text("span", "cell-primary", deviceName(device)));
      if (device.is_gateway) {
        nameRow.appendChild(WG.badge("Gateway", "info", "shield"));
      }
      if (device.is_self) {
        nameRow.appendChild(WG.badge("Perangkat ini", "violet", "activity"));
      }
      stack.appendChild(nameRow);
      const subText = device.label
        ? device.hostname || device.vendor || device.device_key || ""
        : device.vendor || device.hostname || device.device_key || "";
      if (subText) stack.appendChild(WG.text("div", "cell-sub", subText));
      nameCell.appendChild(stack);
      row.appendChild(nameCell);

      // Alamat
      const addressCell = document.createElement("td");
      const address = document.createElement("div");
      address.className = "addr-stack";
      address.appendChild(
        WG.text("span", device.mac ? "" : "addr-muted", device.mac || "MAC —")
      );
      address.appendChild(
        WG.text("span", device.ip ? "" : "addr-muted", device.ip || "IP —")
      );
      addressCell.appendChild(address);
      row.appendChild(addressCell);

      // Jenis
      const typeCell = document.createElement("td");
      typeCell.textContent = WG.labelOf("deviceType", device.device_type);
      row.appendChild(typeCell);

      // Status
      const statusCell = document.createElement("td");
      statusCell.appendChild(
        WG.badge(
          WG.labelOf("deviceStatus", device.status),
          statusVariant(device.status)
        )
      );
      row.appendChild(statusCell);

      // Sumber
      const sourceCell = document.createElement("td");
      sourceCell.textContent = WG.labelOf("deviceSource", device.source);
      row.appendChild(sourceCell);

      // Izin
      const authCell = document.createElement("td");
      authCell.appendChild(
        device.is_authorized
          ? WG.badge("Terotorisasi", "success", "check")
          : WG.badge("Belum terotorisasi", "warning", "alert")
      );
      row.appendChild(authCell);

      // Terakhir terlihat
      const seenCell = document.createElement("td");
      seenCell.textContent = WG.formatDateTime(device.last_seen);
      row.appendChild(seenCell);

      // Aksi
      const actionCell = document.createElement("td");
      actionCell.className = "td-actions";
      const group = document.createElement("div");
      group.className = "action-group";
      group.appendChild(
        actionButton("Detail", "info", "btn-ghost", () => openDetail(device.id))
      );
      group.appendChild(
        actionButton("Edit", "edit", "btn-ghost", () => openEdit(device))
      );
      group.appendChild(
        actionButton("Hapus", "trash", "btn-danger-ghost", () =>
          removeDevice(device)
        )
      );
      actionCell.appendChild(group);
      row.appendChild(actionCell);

      tbody.appendChild(row);
    });
  }

  async function loadList() {
    const requestId = ++state.listRequestId;
    const filters = currentFilters();
    showTableLoading();

    try {
      const payload = await WG.api("GET", "/api/devices", {
        query: {
          status: filters.status,
          device_type: filters.device_type,
          limit: state.limit,
          offset: state.offset,
        },
      });
      if (requestId !== state.listRequestId) return;

      const items = Array.isArray(payload.data) ? payload.data : [];
      const meta = payload.meta || {};
      const total = typeof meta.total === "number" ? meta.total : items.length;

      if (items.length === 0 && total > 0 && state.offset > 0) {
        state.offset = Math.max(0, Math.floor((total - 1) / state.limit) * state.limit);
        await loadList();
        return;
      }

      state.items = items;
      state.total = total;
      renderRows(items);
      renderEmpty(total, filters);
      setPagination(total);
    } catch (error) {
      if (requestId !== state.listRequestId) return;
      state.items = [];
      state.total = 0;
      const tbody = byId("devices-table-body");
      WG.clear(tbody);
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 8;
      cell.appendChild(
        WG.errorBlock(error.message || "Daftar perangkat tidak dapat dimuat.")
      );
      row.appendChild(cell);
      tbody.appendChild(row);
      byId("devices-table-wrap").hidden = false;
      byId("devices-empty").hidden = true;
      byId("devices-pagination").hidden = true;
      WG.toast(error.message || "Daftar perangkat tidak dapat dimuat.", "danger");
    }
  }

  function refreshAll() {
    return Promise.all([loadStats(), loadList()]);
  }

  /* ------------------------------------------------------------------ */
  /* Detail                                                              */
  /* ------------------------------------------------------------------ */

  function showDeviceDetail(device) {
    const rows = [
      { label: "Label", value: device.label || "—" },
      { label: "Hostname", value: device.hostname || "—" },
      { label: "Alamat MAC", value: device.mac || "—" },
      { label: "Alamat IP", value: device.ip || "—" },
      { label: "Kunci perangkat", value: device.device_key || "—" },
      { label: "Jenis perangkat", value: WG.labelOf("deviceType", device.device_type) },
      { label: "Status", value: WG.labelOf("deviceStatus", device.status) },
      { label: "Sumber data", value: WG.labelOf("deviceSource", device.source) },
      { label: "Vendor", value: device.vendor || "—" },
      { label: "Gateway", value: device.is_gateway ? "Ya" : "Tidak" },
      { label: "Perangkat ini", value: device.is_self ? "Ya" : "Tidak" },
      { label: "Terotorisasi", value: device.is_authorized ? "Ya" : "Tidak" },
      { label: "Catatan", value: device.notes || "—", full: true },
      { label: "Pertama terlihat", value: WG.formatDateTime(device.first_seen) },
      { label: "Terakhir terlihat", value: WG.formatDateTime(device.last_seen) },
      { label: "Dibuat", value: WG.formatDateTime(device.created_at) },
      { label: "Diperbarui", value: WG.formatDateTime(device.updated_at) },
    ];
    WG.showDetail({
      eyebrow: "Inventaris Perangkat",
      title: deviceName(device),
      subtitle: device.mac || device.ip || device.device_key || "",
      rows: rows,
    });
  }

  async function openDetail(id) {
    try {
      const payload = await WG.api("GET", "/api/devices/" + id);
      showDeviceDetail(payload.data);
    } catch (error) {
      WG.toast(error.message || "Detail perangkat tidak dapat dimuat.", "danger");
    }
  }

  /* ------------------------------------------------------------------ */
  /* Formulir tambah / edit                                              */
  /* ------------------------------------------------------------------ */

  function field(id) {
    return byId(id);
  }

  function clearFormErrors() {
    WG.qsa("[data-error-for]", field("device-form")).forEach((node) => {
      node.textContent = "";
      const wrap = node.closest(".form-field");
      if (wrap) wrap.classList.remove("has-error");
    });
    const box = field("device-form-error");
    box.hidden = true;
    box.textContent = "";
  }

  function showFormError(error) {
    clearFormErrors();
    const box = field("device-form-error");
    box.textContent = error.message || "Permintaan tidak dapat diproses.";
    box.hidden = false;

    const fields = error.fields || {};
    WG.qsa("[data-error-for]", field("device-form")).forEach((node) => {
      const key = node.dataset.errorFor;
      if (key && Object.prototype.hasOwnProperty.call(fields, key)) {
        node.textContent = String(fields[key]);
        const wrap = node.closest(".form-field");
        if (wrap) wrap.classList.add("has-error");
      }
    });
  }

  function setIdentityDisabled(disabled) {
    field("device-mac").disabled = disabled;
    field("device-ip").disabled = disabled;
  }

  function openCreate() {
    const form = field("device-form");
    form.reset();
    field("device-id").value = "";
    setIdentityDisabled(false);
    const sourceWrap = field("device-source-field");
    const source = field("device-source");
    sourceWrap.hidden = false;
    source.disabled = false;
    field("device-identity-note").hidden = true;
    setText("device-form-title", "Tambah Perangkat");
    setText("device-submit", "Simpan Perangkat");
    clearFormErrors();
    if (field("device-dialog").open) field("device-dialog").close();
    field("device-dialog").showModal();
    window.setTimeout(() => field("device-mac").focus(), 30);
  }

  function openEdit(device) {
    const form = field("device-form");
    form.reset();
    field("device-id").value = String(device.id);
    field("device-mac").value = device.mac || "";
    field("device-ip").value = device.ip || "";
    setIdentityDisabled(true);
    field("device-label").value = device.label || "";
    field("device-hostname").value = device.hostname || "";
    field("device-vendor").value = device.vendor || "";
    field("device-type").value = device.device_type || "unknown";
    const sourceWrap = field("device-source-field");
    const source = field("device-source");
    source.value = device.source || "manual";
    sourceWrap.hidden = true;
    source.disabled = true;
    field("device-status").value = device.status || "online";
    field("device-notes").value = device.notes || "";
    field("device-is-gateway").checked = Boolean(device.is_gateway);
    field("device-is-self").checked = Boolean(device.is_self);
    field("device-is-authorized").checked = Boolean(device.is_authorized);
    field("device-identity-note").hidden = false;
    setText("device-form-title", "Edit Perangkat");
    setText("device-submit", "Simpan Perubahan");
    clearFormErrors();
    if (field("device-dialog").open) field("device-dialog").close();
    field("device-dialog").showModal();
    window.setTimeout(() => field("device-label").focus(), 30);
  }

  async function submitForm(event) {
    event.preventDefault();
    clearFormErrors();

    const id = field("device-id").value.trim();
    const isEdit = Boolean(id);
    const mac = field("device-mac").value.trim();
    const ip = field("device-ip").value.trim();

    if (!isEdit && !mac && !ip) {
      showFormError({
        message: "Minimal satu dari alamat MAC atau alamat IP wajib diisi.",
        fields: {
          mac: "Isi alamat MAC atau alamat IP.",
          ip: "Isi alamat MAC atau alamat IP.",
        },
      });
      return;
    }

    const common = {
      device_type: field("device-type").value,
      status: field("device-status").value,
      is_gateway: field("device-is-gateway").checked,
      is_self: field("device-is-self").checked,
      is_authorized: field("device-is-authorized").checked,
    };
    const textFields = {
      label: field("device-label").value.trim(),
      hostname: field("device-hostname").value.trim(),
      vendor: field("device-vendor").value.trim(),
      notes: field("device-notes").value.trim(),
    };

    let payload;
    let method;
    let path;
    if (isEdit) {
      payload = Object.assign({}, common);
      Object.keys(textFields).forEach((key) => {
        payload[key] = textFields[key] || null;
      });
      method = "PATCH";
      path = "/api/devices/" + id;
    } else {
      payload = Object.assign({}, common, {
        source: field("device-source").value,
      });
      if (mac) payload.mac = mac;
      if (ip) payload.ip = ip;
      Object.keys(textFields).forEach((key) => {
        if (textFields[key]) payload[key] = textFields[key];
      });
      method = "POST";
      path = "/api/devices";
    }

    const submit = field("device-submit");
    submit.disabled = true;
    try {
      await WG.api(method, path, { body: payload });
      field("device-dialog").close();
      WG.toast(
        isEdit
          ? "Perangkat berhasil diperbarui."
          : "Perangkat berhasil ditambahkan ke inventaris.",
        "success"
      );
      if (!isEdit) state.offset = 0;
      await refreshAll();
    } catch (error) {
      showFormError(error);
    } finally {
      submit.disabled = false;
    }
  }

  async function removeDevice(device) {
    const confirmed = await WG.confirm({
      title: "Hapus Perangkat",
      message:
        'Hapus perangkat "' +
        deviceName(device) +
        '" dari inventaris? Tindakan ini tidak dapat dibatalkan dan peristiwa penghapusan akan dicatat.',
      confirmLabel: "Hapus Perangkat",
      danger: true,
    });
    if (!confirmed) return;

    try {
      await WG.api("DELETE", "/api/devices/" + device.id);
      WG.toast("Perangkat berhasil dihapus dari inventaris.", "success");
      if (state.items.length === 1 && state.offset > 0) {
        state.offset = Math.max(0, state.offset - state.limit);
      }
      await refreshAll();
    } catch (error) {
      WG.toast(error.message || "Perangkat tidak dapat dihapus.", "danger");
    }
  }

  /* ------------------------------------------------------------------ */
  /* Inisialisasi                                                        */
  /* ------------------------------------------------------------------ */

  function bindEvents() {
    const dialog = field("device-dialog");
    WG.qsa("[data-device-close]", dialog).forEach((button) => {
      button.addEventListener("click", () => dialog.close());
    });
    field("device-form").addEventListener("submit", submitForm);

    field("device-add-btn").addEventListener("click", openCreate);
    field("devices-empty-add").addEventListener("click", openCreate);
    field("devices-refresh-btn").addEventListener("click", refreshAll);

    field("device-filter-status").addEventListener("change", () => {
      state.offset = 0;
      loadList();
    });
    field("device-filter-type").addEventListener("change", () => {
      state.offset = 0;
      loadList();
    });
    field("device-filter-reset").addEventListener("click", () => {
      field("device-filter-status").value = "";
      field("device-filter-type").value = "";
      state.offset = 0;
      loadList();
    });

    field("devices-prev").addEventListener("click", () => {
      if (state.offset <= 0) return;
      state.offset = Math.max(0, state.offset - state.limit);
      loadList();
    });
    field("devices-next").addEventListener("click", () => {
      if (state.offset + state.limit >= state.total) return;
      state.offset += state.limit;
      loadList();
    });
  }

  async function boot() {
    bindEvents();
    try {
      const mode = await WG.getModeState(true);
      state.mode = mode;
      if (!mode.permissions || !mode.permissions.can_inspect_network) {
        showLocked(mode);
        return;
      }
      showUnlocked();
      await refreshAll();
    } catch (error) {
      showLocked(null, error.message || "Status mode tidak dapat dimuat dari server lokal.");
      WG.toast(error.message || "Status mode tidak dapat dimuat.", "danger");
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();

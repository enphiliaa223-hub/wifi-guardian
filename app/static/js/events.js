/* WiFi Guardian — halaman Peristiwa Keamanan. */
(function () {
  "use strict";

  const WG = window.WG;
  if (!WG) return;

  const SEVERITIES = ["info", "warning", "critical"];
  const SEVERITY_VARIANT = {
    info: "info",
    warning: "warning",
    critical: "danger",
  };

  const state = {
    limit: 15,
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

  function currentFilters() {
    return {
      event_type: byId("event-filter-type").value,
      severity: byId("event-filter-severity").value,
      acknowledged: byId("event-filter-ack").value,
    };
  }

  function metaTotal(payload, fallbackItems) {
    if (payload && payload.meta && typeof payload.meta.total === "number") {
      return payload.meta.total;
    }
    return Array.isArray(fallbackItems) ? fallbackItems.length : 0;
  }

  async function loadStats() {
    const requests = [
      { id: "event-stat-total", query: { limit: 1 } },
      {
        id: "event-stat-unack",
        query: { limit: 1, acknowledged: "false" },
      },
      {
        id: "event-stat-warning",
        query: { limit: 1, severity: "warning" },
      },
      {
        id: "event-stat-critical",
        query: { limit: 1, severity: "critical" },
      },
    ];

    const results = await Promise.allSettled(
      requests.map((request) =>
        WG.api("GET", "/api/events", { query: request.query })
      )
    );

    results.forEach((result, index) => {
      const id = requests[index].id;
      if (result.status === "fulfilled") {
        const items = Array.isArray(result.value.data) ? result.value.data : [];
        setText(id, metaTotal(result.value, items));
      } else {
        setText(id, "—");
      }
    });
  }

  function showLoading() {
    const list = byId("events-list");
    WG.clear(list);
    list.hidden = false;
    const block = document.createElement("div");
    block.className = "loading-block";
    block.appendChild(
      WG.text("span", "skeleton skeleton-text", "Memuat riwayat peristiwa…")
    );
    list.appendChild(block);
    byId("events-empty").hidden = true;
    byId("events-pagination").hidden = true;
  }

  function setPagination(total) {
    const pagination = byId("events-pagination");
    if (total === 0) {
      pagination.hidden = true;
      return;
    }
    pagination.hidden = false;
    const offset = state.offset;
    const end = offset + state.items.length;
    setText(
      "events-page-info",
      "Menampilkan " +
        (offset + 1) +
        "–" +
        end +
        " dari " +
        total +
        " peristiwa"
    );
    byId("events-prev").disabled = offset <= 0;
    byId("events-next").disabled = offset + state.limit >= total;
  }

  function metaItem(iconName, textValue) {
    const item = document.createElement("span");
    item.className = "event-meta-item";
    item.appendChild(WG.icon(iconName, 12));
    item.appendChild(document.createTextNode(String(textValue)));
    return item;
  }

  function renderList(items, filters, total) {
    const list = byId("events-list");
    const empty = byId("events-empty");
    WG.clear(list);

    const hasFilters = Boolean(
      filters.event_type || filters.severity || filters.acknowledged
    );

    if (total === 0) {
      list.hidden = true;
      empty.hidden = false;
      setText(
        "events-empty-text",
        hasFilters
          ? "Tidak ada peristiwa yang cocok dengan filter jenis, tingkat keparahan, atau status tinjauan yang dipilih."
          : "Belum ada peristiwa yang tercatat di database lokal."
      );
      const reset = byId("events-empty-reset");
      if (reset) reset.hidden = !hasFilters;
      setText("events-total-label", "0 peristiwa");
      setPagination(0);
      return;
    }

    list.hidden = false;
    empty.hidden = true;
    setText("events-total-label", total + " peristiwa");

    items.forEach((event) => {
      const severity = SEVERITIES.includes(event.severity) ? event.severity : "info";
      const row = document.createElement("article");
      row.className = "event-row";

      const sev = document.createElement("span");
      sev.className = "event-severity event-severity-" + severity;
      sev.appendChild(WG.icon(severity === "info" ? "info" : "alert", 16));
      row.appendChild(sev);

      const main = document.createElement("div");
      main.className = "event-main";

      const titleRow = document.createElement("div");
      titleRow.className = "event-title-row";
      titleRow.appendChild(WG.text("span", "event-title", event.title || "Peristiwa"));
      titleRow.appendChild(
        WG.badge(WG.labelOf("eventType", event.event_type), "outline")
      );
      titleRow.appendChild(
        WG.badge(
          WG.labelOf("severity", event.severity),
          SEVERITY_VARIANT[severity]
        )
      );
      if (event.acknowledged) {
        titleRow.appendChild(WG.badge("Sudah diketahui", "success", "check"));
      } else {
        titleRow.appendChild(WG.badge("Belum diketahui", "warning"));
      }
      main.appendChild(titleRow);

      main.appendChild(
        WG.text("p", "event-message", event.message || "—")
      );

      const meta = document.createElement("div");
      meta.className = "event-meta";
      meta.appendChild(metaItem("info", "ID #" + event.id));
      meta.appendChild(
        metaItem("activity", "Sumber: " + WG.labelOf("eventSource", event.source))
      );
      if (event.related_device_id !== null && event.related_device_id !== undefined) {
        meta.appendChild(
          metaItem("devices", "Perangkat #" + event.related_device_id)
        );
      }
      if (event.acknowledged && event.acknowledged_at) {
        meta.appendChild(
          metaItem("check", "Diketahui " + WG.formatDateTime(event.acknowledged_at))
        );
      }
      main.appendChild(meta);
      row.appendChild(main);

      const side = document.createElement("div");
      side.className = "event-side";
      side.appendChild(
        WG.text("span", "event-time", WG.formatDateTime(event.created_at))
      );

      const actions = document.createElement("div");
      actions.className = "event-actions";

      const detailBtn = document.createElement("button");
      detailBtn.type = "button";
      detailBtn.className = "btn btn-ghost btn-sm";
      detailBtn.appendChild(WG.icon("info", 14));
      detailBtn.appendChild(document.createTextNode("Detail"));
      detailBtn.addEventListener("click", () => openDetail(event.id));
      actions.appendChild(detailBtn);

      if (!event.acknowledged) {
        const ackBtn = document.createElement("button");
        ackBtn.type = "button";
        ackBtn.className = "btn btn-ghost btn-sm";
        ackBtn.appendChild(WG.icon("check", 14));
        ackBtn.appendChild(document.createTextNode("Tandai Diketahui"));
        ackBtn.addEventListener("click", () => acknowledge(event.id, ackBtn));
        actions.appendChild(ackBtn);
      }

      side.appendChild(actions);
      row.appendChild(side);
      list.appendChild(row);
    });
  }

  async function loadList() {
    const requestId = ++state.requestId;
    const filters = currentFilters();
    showLoading();

    try {
      const payload = await WG.api("GET", "/api/events", {
        query: {
          event_type: filters.event_type,
          severity: filters.severity,
          acknowledged: filters.acknowledged,
          limit: state.limit,
          offset: state.offset,
        },
      });
      if (requestId !== state.requestId) return;

      const items = Array.isArray(payload.data) ? payload.data : [];
      const total = metaTotal(payload, items);

      if (items.length === 0 && total > 0 && state.offset > 0) {
        state.offset = Math.max(0, Math.floor((total - 1) / state.limit) * state.limit);
        await loadList();
        return;
      }

      state.items = items;
      state.total = total;
      renderList(items, filters, total);
      setPagination(total);
    } catch (error) {
      if (requestId !== state.requestId) return;
      state.items = [];
      state.total = 0;
      const list = byId("events-list");
      WG.clear(list);
      list.hidden = false;
      list.appendChild(
        WG.errorBlock(error.message || "Riwayat peristiwa tidak dapat dimuat.")
      );
      byId("events-empty").hidden = true;
      byId("events-pagination").hidden = true;
      setText("events-total-label", "gagal memuat");
      WG.toast(error.message || "Riwayat peristiwa tidak dapat dimuat.", "danger");
    }
  }

  async function openDetail(id) {
    const cached = state.items.find((item) => item.id === id) || null;
    try {
      const payload = await WG.api("GET", "/api/events/" + id);
      WG.showEventDetail(payload.data);
    } catch (error) {
      if (cached) {
        WG.showEventDetail(cached);
      } else {
        WG.toast(error.message || "Detail peristiwa tidak dapat dimuat.", "danger");
      }
    }
  }

  async function acknowledge(id, button) {
    if (button) button.disabled = true;
    try {
      const payload = await WG.api("POST", "/api/events/" + id + "/acknowledge");
      const updated = payload.data || {};
      const prefix = updated.title ? 'Peristiwa "' + updated.title + '"' : "Peristiwa";
      WG.toast(prefix + " ditandai telah diketahui.", "success");
      await Promise.all([loadList(), loadStats()]);
    } catch (error) {
      if (button) button.disabled = false;
      WG.toast(error.message || "Peristiwa tidak dapat ditandai.", "danger");
    }
  }

  function resetFilters() {
    byId("event-filter-type").value = "";
    byId("event-filter-severity").value = "";
    byId("event-filter-ack").value = "";
    state.offset = 0;
    loadList();
  }

  function bindEvents() {
    ["event-filter-type", "event-filter-severity", "event-filter-ack"].forEach(
      (id) => {
        byId(id).addEventListener("change", () => {
          state.offset = 0;
          loadList();
        });
      }
    );
    byId("event-filter-reset").addEventListener("click", resetFilters);
    byId("events-empty-reset").addEventListener("click", resetFilters);
    byId("events-refresh-btn").addEventListener("click", () => {
      Promise.all([loadStats(), loadList()]);
    });
    byId("events-prev").addEventListener("click", () => {
      if (state.offset <= 0) return;
      state.offset = Math.max(0, state.offset - state.limit);
      loadList();
    });
    byId("events-next").addEventListener("click", () => {
      if (state.offset + state.limit >= state.total) return;
      state.offset += state.limit;
      loadList();
    });
  }

  function init() {
    bindEvents();
    Promise.all([loadStats(), loadList()]);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();

/* WiFi Guardian — perender topologi jaringan berbasis SVG.
   Seluruh simpul dibuat dari data inventaris API; tidak ada data contoh. */
(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";

  function svgEl(name, attrs) {
    const node = document.createElementNS(SVG_NS, name);
    if (attrs) {
      Object.keys(attrs).forEach((key) => node.setAttribute(key, String(attrs[key])));
    }
    return node;
  }

  function truncate(value, maxLength) {
    const clean = String(value === undefined || value === null ? "" : value).trim();
    if (clean.length <= maxLength) return clean;
    return clean.slice(0, Math.max(1, maxLength - 1)) + "…";
  }

  function deviceLabel(device) {
    if (!device) return "Perangkat";
    return (
      device.label ||
      device.hostname ||
      device.ip ||
      device.mac ||
      device.device_key ||
      "Perangkat"
    );
  }

  function deviceSub(device) {
    if (!device) return "";
    if (device.placeholder) return "Belum ditandai";
    if (device.ip) return device.ip;
    if (device.mac) return device.mac;
    const type = window.WG ? window.WG.labelOf("deviceType", device.device_type) : device.device_type;
    return type || "—";
  }

  function statusClass(status) {
    if (status === "online") return "topo-status-online";
    if (status === "offline") return "topo-status-offline";
    return "topo-status-unknown";
  }

  function nodeClasses(device, isPlaceholder) {
    const classes = ["topo-node"];
    if (isPlaceholder) classes.push("topo-node-placeholder");
    else if (device.is_gateway) classes.push("topo-node-gateway");
    else if (device.is_self) classes.push("topo-node-self");
    else classes.push("topo-node-device");
    return classes.join(" ");
  }

  function defaultInfoRows(device) {
    const WG = window.WG;
    const label = WG.labelOf.bind(WG);
    const rows = [
      { label: "Label", value: device.label || "—" },
      { label: "Hostname", value: device.hostname || "—" },
      { label: "Alamat MAC", value: device.mac || "—" },
      { label: "Alamat IP", value: device.ip || "—" },
      { label: "Jenis perangkat", value: label("deviceType", device.device_type) },
      { label: "Status", value: label("deviceStatus", device.status) },
      { label: "Sumber data", value: label("deviceSource", device.source) },
      { label: "Kunci perangkat", value: device.device_key || "—" },
      { label: "Gateway", value: device.is_gateway ? "Ya" : "Tidak" },
      { label: "Perangkat ini", value: device.is_self ? "Ya" : "Tidak" },
      { label: "Terotorisasi", value: device.is_authorized ? "Ya" : "Tidak" },
      { label: "Pertama terlihat", value: WG.formatDateTime(device.first_seen) },
      { label: "Terakhir terlihat", value: WG.formatDateTime(device.last_seen) },
      { label: "Catatan", value: device.notes || "—", full: true },
    ];
    return rows;
  }

  function attachSelect(device, group, onSelect) {
    if (!device || !device.id) return;
    group.classList.add("topo-node-clickable");
    group.setAttribute("tabindex", "0");
    group.setAttribute("role", "button");
    group.setAttribute("aria-label", "Lihat detail perangkat " + deviceLabel(device));
    function open() {
      if (typeof onSelect === "function") {
        onSelect(device);
        return;
      }
      if (window.WG && WG.showDetail) {
        WG.showDetail({
          eyebrow: "Perangkat",
          title: deviceLabel(device),
          subtitle: device.mac || device.ip || device.device_key || "",
          rows: defaultInfoRows(device),
        });
      }
    }
    group.addEventListener("click", open);
    group.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        open();
      }
    });
  }

  function appendNode(svg, device, centerX, centerY, options) {
    const isPlaceholder = !!device.placeholder;
    const width = 152;
    const height = 62;
    const group = svgEl("g", {
      class: nodeClasses(device, isPlaceholder),
      transform: "translate(" + centerX + "," + centerY + ")",
    });

    const title = svgEl("title");
    title.textContent = isPlaceholder
      ? "Gateway belum ditandai pada inventaris"
      : deviceLabel(device) + " — " + deviceSub(device);
    group.appendChild(title);

    group.appendChild(
      svgEl("rect", {
        class: "topo-node-rect",
        x: -width / 2,
        y: -height / 2,
        width: width,
        height: height,
        rx: 2,
      })
    );
    group.appendChild(
      svgEl("rect", {
        class: "topo-node-accent",
        x: -width / 2,
        y: -height / 2 + 10,
        width: 4,
        height: height - 20,
        rx: 0,
      })
    );

    const label = svgEl("text", {
      class: "topo-node-label",
      x: -width / 2 + 15,
      y: -7,
    });
    label.textContent = isPlaceholder ? "Gateway" : truncate(deviceLabel(device), 18);
    group.appendChild(label);

    const sub = svgEl("text", {
      class: "topo-node-sub",
      x: -width / 2 + 15,
      y: 11,
    });
    sub.textContent = isPlaceholder ? "Belum ditandai" : truncate(deviceSub(device), 21);
    group.appendChild(sub);

    const status = device.status || "unknown";
    group.appendChild(
      svgEl("circle", {
        class: "topo-node-status " + statusClass(status),
        cx: width / 2 - 15,
        cy: -height / 2 + 16,
        r: 5,
      })
    );

    if (!isPlaceholder) attachSelect(device, group, options.onSelect);
    svg.appendChild(group);
  }

  function renderTopology(container, devices, options) {
    if (!container) return { rendered: 0, hidden: 0 };
    const opts = options || {};
    const compact = !!opts.compact;
    const list = Array.isArray(devices) ? devices.slice() : [];

    const WG = window.WG;
    const clear = WG ? WG.clear : null;
    if (clear) clear(container);
    else container.textContent = "";

    const gatewayDevice = list.find((device) => device.is_gateway) || null;
    const selfDevice =
      list.find((device) => device.is_self && device !== gatewayDevice) || null;
    const others = list.filter(
      (device) => device !== gatewayDevice && device !== selfDevice
    );

    const maxOthers = compact ? 4 : 10;
    const visibleOthers = others.slice(0, maxOthers);
    const hiddenCount = Math.max(0, others.length - visibleOthers.length);

    const gatewayNode =
      gatewayDevice ||
      {
        placeholder: true,
        label: "Gateway belum ditandai",
        sub: "Aktifkan opsi gateway pada perangkat",
      };

    const width = 960;
    const gatewayY = 82;
    const selfY = 224;
    const otherStartY = selfDevice ? 356 : 288;
    const rowGap = 118;
    const perRow = compact ? 4 : 5;
    const rowCount = Math.max(1, Math.ceil(visibleOthers.length / perRow));
    const lastRowY = otherStartY + (rowCount - 1) * rowGap;
    let height = selfDevice ? 292 : 188;
    if (visibleOthers.length > 0) height = lastRowY + 76;

    const stage = document.createElement("div");
    stage.className = "topology-stage" + (compact ? " topology-stage-compact" : "");
    const svg = svgEl("svg", {
      class: "topology-svg",
      viewBox: "0 0 " + width + " " + height,
      role: "img",
      "aria-label": "Topologi jaringan dengan " + list.length + " perangkat terdaftar",
    });

    // Baris tepi terlebih dahulu agar simpul tampil di atas garis.
    const edges = svgEl("g", { class: "topology-edges" });

    if (selfDevice) {
      edges.appendChild(
        svgEl("line", {
          class: "topo-edge topo-edge-dashed",
          x1: width / 2,
          y1: gatewayY + 31,
          x2: width / 2,
          y2: selfY - 31,
        })
      );
    }

    const positions = [];
    visibleOthers.forEach((device, index) => {
      const row = Math.floor(index / perRow);
      const offset = index % perRow;
      const itemsInRow = Math.min(perRow, visibleOthers.length - row * perRow);
      const step = 880 / itemsInRow;
      const x = 40 + step * (offset + 0.5);
      const y = otherStartY + row * rowGap;
      positions.push({ device: device, x: x, y: y });
      const controlX = (width / 2 + x) / 2;
      const controlY = y - 78;
      edges.appendChild(
        svgEl("path", {
          class: "topo-edge",
          d:
            "M " + width / 2 + " " + (gatewayY + 31) +
            " Q " + controlX + " " + controlY + " " + x + " " + (y - 31),
        })
      );
    });

    svg.appendChild(edges);

    appendNode(svg, gatewayNode, width / 2, gatewayY, opts);
    if (selfDevice) appendNode(svg, selfDevice, width / 2, selfY, opts);
    positions.forEach((position) => {
      appendNode(svg, position.device, position.x, position.y, opts);
    });

    stage.appendChild(svg);
    container.appendChild(stage);

    if (hiddenCount > 0) {
      const note = document.createElement("p");
      note.className = "topo-more-note";
      note.textContent =
        "Menampilkan " + (visibleOthers.length + (gatewayDevice ? 1 : 0) + (selfDevice ? 1 : 0)) +
        " dari " + list.length + " perangkat. " + hiddenCount +
        " perangkat lainnya tersedia di halaman Perangkat.";
      container.appendChild(note);
    }

    return { rendered: list.length - hiddenCount, hidden: hiddenCount };
  }

  function renderTopologyEmpty(container, options) {
    if (!container) return;
    const opts = options || {};
    if (window.WG) WG.clear(container);
    else container.textContent = "";

    const wrapper = document.createElement("div");
    wrapper.className = "empty-state";
    const iconBox = document.createElement("div");
    iconBox.className = "empty-icon";
    if (window.WG) iconBox.appendChild(WG.icon("network", 24));
    wrapper.appendChild(iconBox);

    const title = document.createElement("h3");
    title.textContent = "Belum ada perangkat pada inventaris";
    wrapper.appendChild(title);

    const paragraph = document.createElement("p");
    paragraph.textContent =
      opts.message ||
      "Tambahkan perangkat pada Mode B agar topologi jaringan dapat digambarkan dari data nyata.";
    wrapper.appendChild(paragraph);

    const link = document.createElement("a");
    link.className = "btn btn-primary btn-sm";
    link.href = opts.href || "/devices";
    if (window.WG) link.appendChild(WG.icon("plus", 14));
    link.appendChild(document.createTextNode(opts.actionLabel || "Tambah Perangkat"));
    wrapper.appendChild(link);

    container.appendChild(wrapper);
  }

  function renderTopologyLocked(container, options) {
    if (!container) return;
    const opts = options || {};
    if (window.WG) WG.clear(container);
    else container.textContent = "";

    const wrapper = document.createElement("div");
    wrapper.className = "locked-inline";
    if (window.WG) wrapper.appendChild(WG.icon("lock", 20));

    const content = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = "Topologi memerlukan Mode B";
    content.appendChild(title);

    const paragraph = document.createElement("p");
    paragraph.className = "text-small text-muted";
    paragraph.textContent =
      opts.message ||
      "Data topologi berasal dari inventaris perangkat yang hanya dapat diakses pada Mode B (Pertahanan Jaringan Rumah).";
    content.appendChild(paragraph);

    const button = document.createElement("button");
    button.type = "button";
    button.className = "btn btn-primary btn-sm";
    button.setAttribute("data-open-mode-dialog", "");
    button.setAttribute("data-preselect-mode", "B");
    if (window.WG) button.appendChild(WG.icon("shield", 14));
    button.appendChild(document.createTextNode("Beralih ke Mode B"));
    content.appendChild(button);

    wrapper.appendChild(content);
    container.appendChild(wrapper);
  }

  window.WG = window.WG || {};
  window.WG.renderTopology = renderTopology;
  window.WG.renderTopologyEmpty = renderTopologyEmpty;
  window.WG.renderTopologyLocked = renderTopologyLocked;
})();

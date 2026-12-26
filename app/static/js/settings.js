/* WiFi Guardian — halaman Pengaturan & Mode Keselamatan. */
(function () {
  "use strict";

  const WG = window.WG;
  if (!WG) return;

  const LOOPBACK_HOSTS = ["127.0.0.1", "localhost", "::1", "[::1]"];
  const MODE_VARIANT = { A: "info", B: "success", C: "violet" };
  const MODE_CARD_VARIANT = { A: "info", B: "success", C: "violet" };
  const PERMISSION_META = {
    can_inspect_network: {
      icon: "network",
      label: "Inspeksi jaringan",
    },
    can_run_monitoring: {
      icon: "activity",
      label: "Pemantauan jaringan",
    },
    can_open_isolated_lab: {
      icon: "shield",
      label: "Lab simulasi terisolasi",
    },
  };

  function byId(id) {
    return document.getElementById(id);
  }

  function setText(id, value) {
    const node = byId(id);
    if (node) node.textContent = String(value);
  }

  function setBadge(id, textValue, variant, iconName) {
    const badge = byId(id);
    if (!badge) return;
    badge.className = "badge badge-" + variant;
    WG.clear(badge);
    if (iconName) badge.appendChild(WG.icon(iconName, 12));
    badge.appendChild(document.createTextNode(String(textValue)));
  }

  function makeChip(textValue, iconName, modifier) {
    const chip = document.createElement("span");
    chip.className = "chip" + (modifier ? " " + modifier : "");
    if (iconName) chip.appendChild(WG.icon(iconName, 13));
    chip.appendChild(document.createTextNode(String(textValue)));
    return chip;
  }

  function errorMessage(error, fallback) {
    return (error && error.message) || fallback;
  }

  function isLoopbackHost() {
    return LOOPBACK_HOSTS.includes(window.location.hostname);
  }

  /* ------------------------------------------------------------------ */
  /* Mode aktif & kartu mode                                              */
  /* ------------------------------------------------------------------ */

  function renderModeBanner(mode) {
    const banner = byId("settings-mode-banner");
    WG.applyModeBanner(banner, mode);
    setText("settings-mode-title", mode.title);
    setText("settings-mode-summary", mode.summary);

    const chips = byId("settings-mode-chips");
    if (chips) {
      WG.clear(chips);
      const allowedCount = ["can_inspect_network", "can_run_monitoring", "can_open_isolated_lab"].filter(
        (key) => mode.permissions && mode.permissions[key]
      ).length;
      chips.appendChild(
        makeChip(
          "Akses jaringan: " + mode.network_access,
          "wifi",
          mode.permissions && mode.permissions.can_inspect_network
            ? "chip-ok"
            : "chip-off"
        )
      );
      if (mode.requires_confirmation) {
        chips.appendChild(
          makeChip("Frasa konfirmasi: " + mode.confirmation_phrase, "lock")
        );
      } else {
        chips.appendChild(makeChip("Tanpa frasa konfirmasi", "check", "chip-ok"));
      }
      chips.appendChild(
        makeChip(
          allowedCount + " dari 3 izin aktif",
          allowedCount > 0 ? "shield" : "lock",
          allowedCount > 0 ? "chip-ok" : "chip-off"
        )
      );
    }

    if (mode.requires_confirmation) {
      setText(
        "settings-mode-confirmed",
        mode.confirmed_at
          ? "Dikonfirmasi " + WG.formatDateTime(mode.confirmed_at)
          : "Belum dikonfirmasi"
      );
    } else {
      setText("settings-mode-confirmed", "Tidak memerlukan konfirmasi");
    }
  }

  function renderModeError(error) {
    const banner = byId("settings-mode-banner");
    if (banner) banner.classList.remove("mode-theme-a", "mode-theme-b", "mode-theme-c");
    setText("settings-mode-title", "Mode tidak dapat dimuat");
    setText(
      "settings-mode-summary",
      errorMessage(error, "Status mode keselamatan tidak tersedia dari server lokal.")
    );
    const chips = byId("settings-mode-chips");
    if (chips) {
      WG.clear(chips);
      chips.appendChild(makeChip("Status izin tidak diketahui", "alert", "chip-off"));
    }
    setText("settings-mode-confirmed", "Tidak tersedia");
    setBadge("settings-mode-badge", "Mode tidak tersedia", "danger", "alert");
  }

  function renderModeCards(currentCode) {
    WG.qsa("[data-mode-card]").forEach((card) => {
      const code = card.dataset.modeCard;
      const current = Boolean(currentCode && code === currentCode);
      card.classList.toggle("is-current", current);
      const tag = card.querySelector("[data-mode-current-tag]");
      if (tag) tag.hidden = !current;
      const select = card.querySelector("[data-mode-select]");
      if (select) {
        select.classList.toggle("is-current-action", current);
      }
    });
  }

  /* ------------------------------------------------------------------ */
  /* Izin mode                                                            */
  /* ------------------------------------------------------------------ */

  function renderPermissions(mode) {
    const list = byId("settings-permissions");
    if (!list) return;

    WG.qsa("[data-permission]", list).forEach((item) => {
      const key = item.dataset.permission;
      const meta = PERMISSION_META[key] || { icon: "shield", label: key };
      const allowed = Boolean(mode && mode.permissions && mode.permissions[key]);

      const iconBox = item.querySelector(".perm-icon");
      if (iconBox) {
        WG.clear(iconBox);
        iconBox.appendChild(WG.icon(allowed ? meta.icon : "lock", 15));
      }

      const badge = item.querySelector(".badge");
      if (badge) {
        badge.className = "badge " + (allowed ? "badge-success" : "badge-neutral");
        WG.clear(badge);
        badge.appendChild(WG.icon(allowed ? "check" : "lock", 12));
        badge.appendChild(
          document.createTextNode(allowed ? "Diizinkan" : "Tidak diizinkan")
        );
      }
      item.classList.toggle("is-denied", !allowed);
      if (mode) {
        item.setAttribute(
          "title",
          meta.label +
            (allowed
              ? " diizinkan pada " + mode.title + "."
              : " tidak diizinkan pada " + mode.title + ".")
        );
      } else {
        item.setAttribute("title", "Izin mode tidak dapat diperiksa.");
      }
    });
  }

  /* ------------------------------------------------------------------ */
  /* Cakupan jaringan & pengaturan                                        */
  /* ------------------------------------------------------------------ */

  function renderScope(scope, settings, mode) {
    const subnet = (scope && scope.subnet) || "";
    const authorizedAt =
      (scope && scope.authorized_at) ||
      (settings && settings.authorized_at) ||
      null;
    const active = Boolean(scope && scope.active && subnet);
    const modeCode = (mode && mode.mode) || (settings && settings.current_mode) || "?";

    const subnetNode = byId("settings-scope-subnet");
    if (subnetNode) {
      subnetNode.textContent = subnet || "Belum ada subnet terotorisasi";
      subnetNode.title = subnet || "";
    }
    setText(
      "settings-scope-authorized",
      authorizedAt
        ? WG.formatDateTime(authorizedAt)
        : "Belum pernah diotorisasi"
    );

    let scopeStatus;
    if (active) {
      scopeStatus = "Aktif pada subnet " + subnet;
    } else if (subnet) {
      scopeStatus = "Tersimpan, tidak aktif pada Mode " + modeCode;
    } else if (modeCode === "B") {
      scopeStatus = "Belum diotorisasi (Mode B siap)";
    } else {
      scopeStatus = "Belum diotorisasi · hanya dapat diatur pada Mode B";
    }
    setText("settings-scope-active", scopeStatus);

    if (settings) {
      setText(
        "settings-monitoring",
        settings.monitoring_enabled
          ? "Penanda aktif di pengaturan (belum berjalan pada Tahap 4)"
          : "Nonaktif — pemantauan otomatis belum berjalan pada Tahap 4"
      );
      setText(
        "settings-mode-confirmed-at",
        settings.mode_confirmed_at
          ? WG.formatDateTime(settings.mode_confirmed_at)
          : "Belum dikonfirmasi"
      );
      setText(
        "settings-discovery-confirmed",
        settings.discovery_confirmed_at
          ? WG.formatDateTime(settings.discovery_confirmed_at)
          : "Belum ada konfirmasi discovery"
      );
    } else {
      setText("settings-monitoring", "Tidak tersedia");
      setText("settings-mode-confirmed-at", "Tidak tersedia");
      setText("settings-discovery-confirmed", "Tidak tersedia");
    }
  }

  function renderScopeError(error) {
    const subnetNode = byId("settings-scope-subnet");
    if (subnetNode) {
      subnetNode.textContent = "Gagal memuat cakupan";
      subnetNode.title = errorMessage(error, "");
    }
    setText("settings-scope-authorized", "—");
    setText("settings-scope-active", "Tidak tersedia");
  }

  function renderSettingsError() {
    setText("settings-monitoring", "Tidak tersedia");
    setText("settings-mode-confirmed-at", "—");
    setText("settings-discovery-confirmed", "—");
  }

  /* ------------------------------------------------------------------ */
  /* Keamanan runtime                                                     */
  /* ------------------------------------------------------------------ */

  function renderSecurityRuntime(health, session, healthError, sessionError) {
    const appName = health && health.app ? health.app : "—";
    const version = health && health.version ? health.version : "—";
    const backendOk = Boolean(health && health.status === "ok");
    const databaseOk = Boolean(health && health.database === "ok");
    const loopback = isLoopbackHost();
    const host = window.location.hostname || "tidak diketahui";
    const token = (session && session.csrf_token) || "";

    setText("sec-app-name", appName);
    setText("sec-app-version", version);
    if (health) {
      setText(
        "sec-backend",
        backendOk
          ? "Sehat (status ok)" + (health.mode ? " · Mode " + health.mode : "")
          : "Status: " + String(health.status || "tidak diketahui")
      );
      setText(
        "sec-database",
        databaseOk ? "Sehat (SQLite lokal)" : "Status: " + String(health.database || "—")
      );
    } else {
      setText(
        "sec-backend",
        "Tidak tersedia" +
          (healthError ? " — " + errorMessage(healthError, "gagal dimuat") : "")
      );
      setText("sec-database", "Tidak tersedia");
    }

    setText("sec-location", window.location.origin);
    setText(
      "sec-loopback",
      loopback ? host + " (loopback)" : host + " (BUKAN loopback)"
    );
    setText(
      "sec-cookie-name",
      session && session.cookie_name ? session.cookie_name : "wifi_guardian_session"
    );
    setText(
      "sec-csrf",
      token
        ? "Aktif · " + token.length + " karakter"
        : "Tidak tersedia" +
            (sessionError
              ? " — " + errorMessage(sessionError, "sesi gagal dimuat")
              : "")
    );

    if (!loopback) {
      setBadge(
        "security-runtime-badge",
        "Host bukan loopback",
        "danger",
        "alert"
      );
    } else if (!health || !backendOk || !databaseOk) {
      setBadge("security-runtime-badge", "Backend perlu diperiksa", "danger", "alert");
    } else if (!session || !token) {
      setBadge("security-runtime-badge", "Sesi perlu dimuat ulang", "warning", "alert");
    } else {
      setBadge("security-runtime-badge", "Runtime sesuai", "success", "check");
    }
  }

  /* ------------------------------------------------------------------ */
  /* Inisialisasi                                                         */
  /* ------------------------------------------------------------------ */

  async function boot() {
    const [modeRes, modesRes, settingsRes, scopeRes, sessionRes, healthRes] =
      await Promise.allSettled([
        WG.getModeState(true),
        WG.api("GET", "/api/modes"),
        WG.api("GET", "/api/settings"),
        WG.api("GET", "/api/network/scope"),
        WG.getSession(true),
        WG.api("GET", "/api/health"),
      ]);

    // Metadata mode dari server dipakai untuk memastikan peta kode mode yang
    // ditampilkan tetap sinkron dengan backend.
    const modes =
      modesRes.status === "fulfilled" && Array.isArray(modesRes.value.data)
        ? modesRes.value.data
        : [];
    const backendModeCodes = new Set(modes.map((item) => item.code));

    const mode = modeRes.status === "fulfilled" ? modeRes.value : null;
    const settings =
      settingsRes.status === "fulfilled" ? settingsRes.value.data || null : null;
    const scope =
      scopeRes.status === "fulfilled" ? scopeRes.value.data || null : null;
    const session = sessionRes.status === "fulfilled" ? sessionRes.value : null;
    const health =
      healthRes.status === "fulfilled" ? healthRes.value.data || null : null;

    let currentCode = mode ? mode.mode : null;
    if (!currentCode && settings && settings.current_mode) {
      currentCode = settings.current_mode;
    }

    if (mode) {
      renderModeBanner(mode);
      setBadge(
        "settings-mode-badge",
        "Mode " + mode.mode,
        MODE_VARIANT[mode.mode] || MODE_CARD_VARIANT[mode.mode] || "neutral",
        "shield"
      );
      renderPermissions(mode);
    } else {
      renderModeError(modeRes.reason);
      renderPermissions(null);
    }

    if (modes.length > 0) {
      WG.qsa("[data-mode-card]").forEach((card) => {
        const code = card.dataset.modeCard;
        const exists = backendModeCodes.has(code);
        card.hidden = !exists;
      });
    }
    renderModeCards(currentCode);

    if (settingsRes.status === "fulfilled") {
      renderScope(scope, settings, mode);
    } else {
      if (scopeRes.status === "fulfilled") {
        renderScope(scope, null, mode);
      } else {
        renderScopeError(scopeRes.reason);
      }
      renderSettingsError();
    }

    renderSecurityRuntime(
      health,
      session,
      healthRes.status === "rejected" ? healthRes.reason : null,
      sessionRes.status === "rejected" ? sessionRes.reason : null
    );

    const failures = [
      modeRes,
      settingsRes,
      scopeRes,
      sessionRes,
      healthRes,
    ].filter((result) => result.status === "rejected");
    if (failures.length > 0) {
      const first = failures[0].reason;
      WG.toast(
        errorMessage(
          first,
          "Sebagian data pengaturan tidak dapat dimuat dari server lokal."
        ),
        "danger"
      );
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();

/* WiFi Guardian — Attack Awareness Lab (Tahap 6, data sintetis). */
(function () {
  "use strict";

  const WG = window.WG;
  if (!WG) return;

  function byId(id) { return document.getElementById(id); }
  function setText(id, value) { const n = byId(id); if (n) n.textContent = String(value); }
  function clear(idOrNode) {
    const n = typeof idOrNode === "string" ? byId(idOrNode) : idOrNode;
    if (n) WG.clear(n);
    return n;
  }

  function showLocked(mode) {
    byId("labs-locked").hidden = false;
    byId("labs-content").hidden = true;
    const msg = byId("labs-locked-message");
    if (msg) {
      msg.textContent = mode
        ? `Mode aktif: ${mode.title}. Laboratorium simulasi interaktif hanya tersedia pada Mode C (Simulasi Terisolasi).`
        : "Mode tidak diketahui. Beralih ke Mode C untuk membuka laboratorium simulasi.";
    }
  }

  function showContent() {
    byId("labs-locked").hidden = true;
    byId("labs-content").hidden = false;
  }

  function detailRow(container, label, value) {
    const row = document.createElement("div");
    row.appendChild(WG.text("span", "detail-label", label));
    row.appendChild(WG.text("span", "detail-value", value == null || value === "" ? "—" : String(value)));
    container.appendChild(row);
  }

  function renderEvilTwin(data) {
    const legit = data.legit_ap || {};
    const evil = data.evil_ap || {};
    setText("et-legit-status", legit.status || "—");
    setText("et-evil-status", evil.status || "—");
    const l = clear("et-legit");
    const e = clear("et-evil");
    [["SSID", "ssid"], ["BSSID", "bssid"], ["Keamanan", "security"], ["Enkripsi", "encryption"], ["Channel", "channel"], ["Sinyal (dBm)", "signal_dbm"], ["Portal", "captive_portal"], ["Vendor", "vendor"]].forEach(([label, key]) => {
      detailRow(l, label, typeof legit[key] === "boolean" ? (legit[key] ? "Ya" : "Tidak") : legit[key]);
      detailRow(e, label, typeof evil[key] === "boolean" ? (evil[key] ? "Ya" : "Tidak") : evil[key]);
    });

    const ind = clear("et-indicators");
    (data.indicators || []).forEach((item) => {
      const row = document.createElement("div");
      row.className = "event-mini-row";
      const sev = document.createElement("span");
      const risk = item.risk === "kritis" ? "critical" : item.risk === "tinggi" ? "critical" : item.risk === "sedang" ? "warning" : "info";
      sev.className = "event-severity event-severity-" + (risk === "critical" ? "critical" : risk === "warning" ? "warning" : "info");
      sev.appendChild(WG.icon(risk === "critical" ? "alert" : "info", 16));
      row.appendChild(sev);
      const main = document.createElement("div");
      main.className = "event-mini-main";
      const title = document.createElement("div");
      title.className = "event-mini-title";
      title.appendChild(WG.text("span", "", item.label || "Indikator"));
      title.appendChild(WG.badge((item.risk || "info").toUpperCase(), item.risk === "kritis" || item.risk === "tinggi" ? "danger" : item.risk === "sedang" ? "warning" : "info"));
      main.appendChild(title);
      main.appendChild(WG.text("div", "event-mini-message", item.note || "—"));
      row.appendChild(main);
      ind.appendChild(row);
    });

    const tl = clear("et-timeline");
    (data.timeline || []).forEach((step) => {
      const row = document.createElement("div");
      row.className = "event-mini-row";
      const num = WG.text("span", "badge badge-neutral", String(step.step || ""));
      row.appendChild(num);
      const main = document.createElement("div");
      main.className = "event-mini-main";
      main.appendChild(WG.text("div", "event-mini-title", step.title || ""));
      main.appendChild(WG.text("div", "event-mini-message", step.detail || ""));
      row.appendChild(main);
      tl.appendChild(row);
    });

    const dec = clear("et-decisions");
    (data.decision_points || []).forEach((dp) => {
      const box = document.createElement("div");
      box.className = "panel";
      box.style.boxShadow = "none";
      box.style.marginTop = "10px";
      const body = document.createElement("div");
      body.className = "panel-body";
      body.appendChild(WG.text("p", "", dp.prompt || ""));
      const opts = document.createElement("div");
      opts.className = "event-mini-list";
      const feedback = WG.text("p", "text-small text-muted", "Pilih jawaban untuk melihat umpan balik.");
      (dp.options || []).forEach((opt) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn btn-ghost btn-sm";
        btn.style.justifyContent = "flex-start";
        btn.style.whiteSpace = "normal";
        btn.textContent = opt.text;
        btn.addEventListener("click", () => {
          feedback.textContent = (opt.safe ? "✅ Aman: " : "⚠️ Risiko: ") + (opt.feedback || "");
          feedback.className = "text-small " + (opt.safe ? "text-success" : "text-danger");
        });
        opts.appendChild(btn);
      });
      body.appendChild(opts);
      body.appendChild(feedback);
      box.appendChild(body);
      dec.appendChild(box);
    });
  }

  function renderMitm(data) {
    const diagram = clear("mitm-diagram");
    const nodes = data.nodes || [];
    const row = document.createElement("div");
    row.className = "event-mini-row";
    row.style.flexWrap = "wrap";
    nodes.forEach((n, idx) => {
      row.appendChild(WG.badge(n.label, n.id === "attacker" ? "danger" : "info"));
      if (idx < nodes.length - 1) row.appendChild(WG.text("span", "", " → "));
    });
    diagram.appendChild(row);
    diagram.appendChild(WG.text("p", "text-small text-muted", "Alur simulasi: Klien ↔ (Penyadap) ↔ Router/AP ↔ Server. Ini diagram edukasi, bukan intersepsi nyata."));

    const http = data.http_flow || {};
    const https = data.https_flow || {};
    setText("mitm-http-plain", http.request_plain + "\n\n" + http.response_plain);
    setText("mitm-http-seen", http.request_seen + "\n\n" + http.response_seen);
    setText("mitm-http-risk", http.risk || "");
    setText("mitm-https-plain", https.request_plain + "\n\n" + https.response_plain);
    setText("mitm-https-seen", https.request_seen + "\n\n" + https.response_seen);
    setText("mitm-https-risk", https.risk || "");

    const tls = clear("mitm-tls");
    (data.tls_steps || []).forEach((step, i) => {
      const item = document.createElement("div");
      item.className = "event-mini-row";
      item.appendChild(WG.badge(String(i + 1), "info"));
      item.appendChild(WG.text("div", "event-mini-message", step));
      tls.appendChild(item);
    });
    const cert = clear("mitm-cert");
    (data.certificate_checks || []).forEach((c) => {
      const item = document.createElement("div");
      item.className = "event-mini-row";
      const s = document.createElement("span"); s.className = "event-severity event-severity-info"; s.appendChild(WG.icon("check", 16)); item.appendChild(s);
      item.appendChild(WG.text("div", "event-mini-message", c));
      cert.appendChild(item);
    });
  }

  function renderFakeLogin(data) {
    const portal = data.portal || {};
    setText("fake-login-warning", portal.warning_banner || "");
    setText("fake-portal-name", portal.display_name || "Portal Fiktif");
    setText("fake-portal-url", portal.fake_url || "—");
    const fields = clear("fake-login-fields");
    (portal.form_fields || []).forEach((f) => {
      const wrap = document.createElement("div");
      wrap.className = "form-field";
      const label = document.createElement("label");
      label.textContent = f.label || f.name;
      label.setAttribute("for", "fake-" + f.name);
      const input = document.createElement("input");
      input.type = "text"; // sengaja text, bukan password
      input.id = "fake-" + f.name;
      input.name = f.name;
      input.placeholder = f.placeholder || "";
      input.autocomplete = "off";
      input.setAttribute("data-dummy", "true");
      wrap.appendChild(label);
      wrap.appendChild(input);
      fields.appendChild(wrap);
    });

    const signs = clear("fake-login-signs");
    (data.phishing_signs || []).forEach((s) => {
      const row = document.createElement("div");
      row.className = "event-mini-row";
      const ic = document.createElement("span"); ic.className = "event-severity event-severity-warning"; ic.appendChild(WG.icon("alert", 16)); row.appendChild(ic);
      const main = document.createElement("div"); main.className = "event-mini-main";
      main.appendChild(WG.text("div", "event-mini-title", s.sign || ""));
      main.appendChild(WG.text("div", "event-mini-message", s.detail || ""));
      row.appendChild(main);
      signs.appendChild(row);
    });
    const safe = clear("fake-login-safe");
    (data.safe_actions || []).forEach((a) => {
      const row = document.createElement("div");
      row.className = "event-mini-row";
      const ic = document.createElement("span"); ic.className = "event-severity event-severity-info"; ic.appendChild(WG.icon("check", 16)); row.appendChild(ic);
      row.appendChild(WG.text("div", "event-mini-message", a));
      safe.appendChild(row);
    });

    const form = byId("fake-login-form");
    const result = byId("fake-login-result");
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      // Jangan kirim ke server. Jangan simpan nilai. Hanya umpan balik edukasi.
      form.querySelectorAll("input[data-dummy]").forEach((i) => { i.value = ""; });
      result.textContent = "✅ Simulasi: input dummy dibuang di browser (tidak dikirim/disimpan). Di portal palsu sungguhan, data seperti ini bisa dicuri. Periksa URL, HTTPS, dan minta portal resmi.";
    });
    byId("fake-login-reset").addEventListener("click", () => {
      form.querySelectorAll("input[data-dummy]").forEach((i) => { i.value = ""; });
      result.textContent = "Input dummy dibersihkan.";
    });
  }

  function renderPublicWifi(data) {
    const grid = clear("public-wifi-scenarios");
    (data.scenarios || []).forEach((s) => {
      const card = document.createElement("article");
      card.className = "stat-card " + (s.risk_level === "tinggi" ? "stat-amber" : "stat-cyan");
      card.appendChild(WG.text("div", "stat-label", s.name || "Skenario"));
      card.appendChild(WG.badge("Risiko: " + (s.risk_level || "-"), s.risk_level === "tinggi" ? "danger" : "warning"));
      const ul = document.createElement("ul");
      ul.className = "text-small";
      ul.style.marginTop = "8px";
      ul.style.paddingLeft = "18px";
      (s.risks || []).forEach((r) => { const li = document.createElement("li"); li.textContent = "Risiko: " + r; ul.appendChild(li); });
      (s.recommended || []).forEach((r) => { const li = document.createElement("li"); li.textContent = "Saran: " + r; ul.appendChild(li); });
      card.appendChild(ul);
      grid.appendChild(card);
    });
    const hv = data.https_vs_http || {};
    setText("pw-http", hv.http || "—");
    setText("pw-https", hv.https || "—");
    const vpn = clear("pw-vpn");
    (data.vpn_notes || []).forEach((n) => { const row = document.createElement("div"); row.className = "event-mini-row"; row.appendChild(WG.text("div", "event-mini-message", n)); vpn.appendChild(row); });
    const cl = clear("pw-checklist");
    (data.checklist || []).forEach((n) => { const row = document.createElement("div"); row.className = "event-mini-row"; const ic=document.createElement("span"); ic.className="event-severity event-severity-info"; ic.appendChild(WG.icon("check",16)); row.appendChild(ic); row.appendChild(WG.text("div","event-mini-message",n)); cl.appendChild(row); });
  }

  function renderQuiz(quiz) {
    setText("quiz-meta", `${quiz.description || "Kuis"} (lulus >= ${quiz.pass_score || 70}%)`);
    const container = clear("quiz-questions");
    (quiz.questions || []).forEach((q, idx) => {
      const box = document.createElement("div");
      box.className = "panel";
      box.style.boxShadow = "none";
      const body = document.createElement("div");
      body.className = "panel-body";
      body.appendChild(WG.text("p", "", `${idx + 1}. ${q.question}`));
      (q.choices || []).forEach((c) => {
        const label = document.createElement("label");
        label.className = "checkbox-field";
        label.style.marginTop = "6px";
        const input = document.createElement("input");
        input.type = "radio";
        input.name = "quiz_" + q.id;
        input.value = c.id;
        const span = document.createElement("span");
        span.appendChild(WG.text("strong", "", c.text));
        label.appendChild(input);
        label.appendChild(span);
        body.appendChild(label);
      });
      box.appendChild(body);
      container.appendChild(box);
    });

    const form = byId("quiz-form");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const answers = {};
      (quiz.questions || []).forEach((q) => {
        const checked = form.querySelector(`input[name="quiz_${q.id}"]:checked`);
        if (checked) answers[q.id] = checked.value;
      });
      try {
        const res = await WG.api("POST", "/api/labs/quiz/grade", { body: { answers } });
        const data = res.data || {};
        const resultBox = byId("quiz-result");
        resultBox.hidden = false;
        resultBox.className = "alert alert-compact " + (data.passed ? "alert-success" : "alert-warning");
        setText("quiz-result-text", `Skor: ${data.score}% (${data.correct_count}/${data.total_count}) — ${data.passed ? "LULUS" : "BELUM LULUS"}.`);
        const details = clear("quiz-details");
        (data.details || []).forEach((d, i) => {
          const row = document.createElement("div");
          row.className = "event-mini-row";
          const ic = document.createElement("span");
          ic.className = "event-severity " + (d.is_correct ? "event-severity-info" : "event-severity-warning");
          ic.appendChild(WG.icon(d.is_correct ? "check" : "alert", 16));
          row.appendChild(ic);
          const main = document.createElement("div");
          main.className = "event-mini-main";
          main.appendChild(WG.text("div", "event-mini-title", `${i + 1}. ${d.is_correct ? "Benar" : "Kurang tepat"}`));
          main.appendChild(WG.text("div", "event-mini-message", d.explanation || ""));
          if (!d.is_correct) {
            main.appendChild(WG.text("div", "text-small text-muted", `Jawaban benar: ${d.correct_text || d.correct_answer}`));
          }
          row.appendChild(main);
          details.appendChild(row);
        });
        // Simpan hasil ke API learning progress/quiz-results yang sudah ada (integrasi DB)
        try {
          await WG.api("POST", "/api/learning/quiz-results", {
            body: {
              quiz_key: "attack-awareness",
              lesson_key: "lab-attack-awareness",
              level: 2,
              correct_count: data.correct_count,
              total_count: data.total_count,
            }
          });
        } catch (e) { /* simpan hasil kuis opsional; penilaian utama sudah tampil */ }
      } catch (err) {
        WG.toast(err.message || "Gagal menilai kuis.", "danger");
      }
    });
    byId("quiz-reset").addEventListener("click", () => {
      form.reset();
      byId("quiz-result").hidden = true;
      clear("quiz-details");
    });
  }

  async function boot() {
    let mode = null;
    try {
      mode = await WG.getModeState(true);
    } catch (e) {
      showLocked(null);
      return;
    }
    const allowed = mode && mode.permissions && mode.permissions.can_open_isolated_lab;
    if (!allowed) {
      showLocked(mode);
      return;
    }
    showContent();
    try {
      const [evil, mitm, fake, pub, quiz] = await Promise.all([
        WG.api("GET", "/api/labs/evil-twin"),
        WG.api("GET", "/api/labs/mitm"),
        WG.api("GET", "/api/labs/fake-login"),
        WG.api("GET", "/api/labs/public-wifi"),
        WG.api("GET", "/api/labs/quiz"),
      ]);
      renderEvilTwin((evil && evil.data) || {});
      renderMitm((mitm && mitm.data) || {});
      renderFakeLogin((fake && fake.data) || {});
      renderPublicWifi((pub && pub.data) || {});
      renderQuiz((quiz && quiz.data) || {});
    } catch (err) {
      WG.toast(err.message || "Gagal memuat data laboratorium.", "danger");
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();

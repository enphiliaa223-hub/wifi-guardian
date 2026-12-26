/* WiFi Guardian — Crypto Lab & Offline PCAP Analysis (Tahap 7). */
(function () {
  "use strict";
  const WG = window.WG;
  if (!WG) return;
  const byId = (id) => document.getElementById(id);
  const setText = (id, v) => { const n = byId(id); if (n) n.textContent = v == null ? "—" : String(v); };
  const clear = (id) => { const n = byId(id); if (n) WG.clear(n); return n; };

  function showLocked(mode) {
    byId("crypto-locked").hidden = false;
    byId("crypto-content").hidden = true;
    const msg = byId("crypto-locked-message");
    if (msg) msg.textContent = mode ? `Mode aktif: ${mode.title}. Lab ini hanya tersedia pada Mode C (Simulasi Terisolasi).` : "Beralih ke Mode C untuk membuka lab.";
  }
  function showContent() { byId("crypto-locked").hidden = true; byId("crypto-content").hidden = false; }

  function renderNotes(containerId, notes) {
    const box = clear(containerId);
    (notes || []).forEach((note) => {
      const row = document.createElement("div");
      row.className = "event-mini-row";
      const ic = document.createElement("span"); ic.className = "event-severity event-severity-info"; ic.appendChild(WG.icon("info", 16)); row.appendChild(ic);
      row.appendChild(WG.text("div", "event-mini-message", note));
      box.appendChild(row);
    });
  }

  async function handleEncrypt(e) {
    e.preventDefault();
    try {
      const res = await WG.api("POST", "/api/crypto/encrypt", { body: { plaintext: byId("enc-plaintext").value } });
      const d = res.data || {};
      setText("enc-algo", d.algorithm);
      setText("enc-plain", d.plaintext);
      setText("enc-key", d.key_b64);
      setText("enc-cipher", d.ciphertext);
      setText("enc-dec", d.decrypted);
      renderNotes("enc-notes", d.notes);
    } catch (err) { WG.toast(err.message || "Gagal enkripsi demo.", "danger"); }
  }

  async function handleHash(e) {
    e.preventDefault();
    try {
      const res = await WG.api("POST", "/api/crypto/hash", { body: { text: byId("hash-text").value } });
      const d = res.data || {};
      setText("hash-input", d.input);
      setText("hash-out", d.hash_hex);
      setText("hash-alt-input", d.altered_input);
      setText("hash-alt-out", d.altered_hash_hex);
      renderNotes("hash-notes", d.notes);
    } catch (err) { WG.toast(err.message || "Gagal hashing demo.", "danger"); }
  }

  async function handleSignature(e) {
    e.preventDefault();
    try {
      const res = await WG.api("POST", "/api/crypto/signature", { body: { message: byId("sig-message").value } });
      const d = res.data || {};
      setText("sig-algo", d.algorithm);
      setText("sig-msg", d.message);
      setText("sig-sig", d.signature_b64);
      setText("sig-valid", d.verification_valid && d.verification_valid.valid ? "VALID (pesan asli)" : "TIDAK VALID");
      setText("sig-tampered", d.verification_tampered && d.verification_tampered.valid ? "VALID" : "DITOLAK (pesan diubah)");
      setText("sig-pubkey", d.public_key_pem_preview || "—");
      renderNotes("sig-notes", d.notes);
    } catch (err) { WG.toast(err.message || "Gagal demo tanda tangan.", "danger"); }
  }

  async function loadSamples() {
    const sel = byId("pcap-select");
    WG.clear(sel);
    try {
      const res = await WG.api("GET", "/api/crypto/pcap/samples");
      const items = (res && res.data) || [];
      if (!items.length) {
        const opt = document.createElement("option"); opt.value = ""; opt.textContent = "Tidak ada file PCAP di samples/"; sel.appendChild(opt);
        return;
      }
      items.forEach((it) => {
        const opt = document.createElement("option");
        opt.value = it.name;
        opt.textContent = `${it.name} (${it.size_bytes} byte)`;
        sel.appendChild(opt);
      });
    } catch (err) { WG.toast(err.message || "Gagal memuat daftar PCAP.", "danger"); }
  }

  function renderPcapTable(rows) {
    const tbody = clear("pcap-table-body");
    if (!rows || !rows.length) {
      const tr = document.createElement("tr"); const td = document.createElement("td"); td.colSpan = 6; td.className = "table-empty"; td.textContent = "Tidak ada paket."; tr.appendChild(td); tbody.appendChild(tr); return;
    }
    rows.forEach((r) => {
      const tr = document.createElement("tr");
      [r.no, r.protocol, r.src, r.dst, r.length, r.info].forEach((v) => {
        const td = document.createElement("td"); td.textContent = v == null ? "—" : String(v); tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
  }

  async function analyzePcap() {
    const filename = byId("pcap-select").value;
    if (!filename) { WG.toast("Pilih file PCAP terlebih dahulu.", "warning"); return; }
    try {
      const res = await WG.api("POST", "/api/crypto/pcap/analyze", { body: { filename } });
      const d = res.data || {};
      setText("pcap-file", d.filename);
      setText("pcap-total", d.total_packets);
      setText("pcap-bytes", d.total_bytes);
      setText("pcap-protos", (d.protocol_counts || []).map((x) => `${x.value}:${x.count}`).join(", "));
      setText("pcap-src", (d.top_source_ips || []).map((x) => `${x.value} (${x.count})`).join(", "));
      setText("pcap-dst", (d.top_destination_ips || []).map((x) => `${x.value} (${x.count})`).join(", "));
      renderPcapTable(d.packets || []);
      renderNotes("pcap-notes", d.notes);
    } catch (err) { WG.toast(err.message || "Gagal menganalisis PCAP.", "danger"); }
  }

  async function boot() {
    let mode = null;
    try { mode = await WG.getModeState(true); } catch (e) { showLocked(null); return; }
    if (!(mode && mode.permissions && mode.permissions.can_open_isolated_lab)) { showLocked(mode); return; }
    showContent();
    byId("enc-form").addEventListener("submit", handleEncrypt);
    byId("hash-form").addEventListener("submit", handleHash);
    byId("sig-form").addEventListener("submit", handleSignature);
    byId("pcap-analyze-btn").addEventListener("click", analyzePcap);
    byId("pcap-refresh-btn").addEventListener("click", loadSamples);
    await loadSamples();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();

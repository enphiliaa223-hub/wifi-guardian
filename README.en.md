<div align="center">

**English** | [Bahasa Indonesia](README.md)

![WiFi Guardian banner](assets/banner.svg)

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white) ![Flask](https://img.shields.io/badge/Flask-000000?style=for-the-badge&logo=flask&logoColor=white) ![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white) ![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=white) ![HTML](https://img.shields.io/badge/HTML-E34F26?style=for-the-badge&logo=html5&logoColor=white) ![CSS](https://img.shields.io/badge/CSS-1572B6?style=for-the-badge&logo=css3&logoColor=white) ![Chart.js](https://img.shields.io/badge/Chart.js-FF6384?style=for-the-badge) ![Scapy](https://img.shields.io/badge/Scapy-1E88E5?style=for-the-badge) ![Cryptography](https://img.shields.io/badge/Cryptography-6D28D9?style=for-the-badge) ![pytest](https://img.shields.io/badge/pytest-0A9EDC?style=for-the-badge)

</div>

## About

**WiFi Guardian** is a local web app (Flask, Python, SQLite) for learning network and Wi-Fi security from the defensive side. It binds only to loopback `127.0.0.1:5000` and provides three safety modes: **A — Education**, **B — Home Network Defense** (passive inspection), and **C — Isolated Simulation** (synthetic labs). Key features include a passive device inventory from the neighbour table, change monitoring and topology, Evil Twin/MITM/Fake Login/Public Wi-Fi labs, a security quiz, offline crypto & PCAP labs, a Security Auditor with a transparent score, HTML/PDF reports, and a Learning Path. This app is **not** a hacking tool or a tool for auditing other people's networks; all simulations use synthetic/dummy data.

## More Docs

- [Project documentation](docs/README.md) — user guide, technical docs, troubleshooting, security.
- [Original project README](README-PROYEK.md) — full feature list, installation, safety boundaries, and docs index (Indonesian).
- [Technical documentation](docs/DOKUMENTASI_TEKNIS.md) — architecture, API endpoints, and database (Indonesian).

## Key Features

- Three safety modes: A Education, B Home Network Defense, C Isolated Simulation.
- Passive local network inspection (IP/subnet/gateway/DNS/interface) and device inventory from the neighbour table — no scanning or packet capture.
- Monitoring of device/gateway/DNS/interface/connection changes and topology from real inventory data.
- Synthetic simulation labs: Evil Twin Simulator, MITM Simulator, Fake Login Awareness, Public Wi-Fi Lab, and Security Quiz.
- Cryptography lab (demo encryption/decryption, SHA-256, digital signature) and offline PCAP analysis from `samples/`.
- Internal Security Auditor with a transparent score, HTML/PDF reports (HTML fallback), and a progress-based Learning Path.
- Indonesian-language UI with fully local assets and no CDN (Chart.js 4.1.1 bundled under `app/static/vendor/`).
- 15 pytest test modules covering the API, database, frontend, security, and report auditing.

## Languages & Tech Stack

| Language / Technology | Role |
|---|---|
| Python 3 + Flask | Backend API and web |
| SQLite | Local database (created at runtime under `data/`) |
| Jinja2 + CSS + modular JavaScript | Local frontend without a CDN |
| Chart.js 4.1.1 (local vendor) | Dashboard and statistics charts |
| Scapy | Offline PCAP parsing from `samples/` |
| cryptography | Encryption, hashing, and digital-signature labs |
| WeasyPrint (optional) | PDF export with HTML fallback |
| pytest + compileall | Automated tests and syntax checks |

## Preview

![WiFi Guardian preview](assets/preview.svg)

## Project Structure

```text
wifi-guardian/
├── app/                  # Flask app: core, routes, services, templates, static
│   ├── core/             # config, modes, safety guard, security, validators
│   ├── routes/           # web + API blueprints (system, network, labs, crypto, reports, ...)
│   ├── services/         # devices, events, labs, network, crypto/PCAP, auditor, reports
│   ├── static/           # CSS, JS modular, favicon, Chart.js lokal (vendor)
│   └── templates/        # dashboard, devices, events, labs, crypto, network, reports, settings, learning
├── data/                 # runtime (DB SQLite, uploads, reports) — isi runtime tidak di-commit
├── docs/                 # panduan pengguna, teknis, troubleshooting, keamanan, arsitektur Rust
├── samples/              # synthetic_lab.pcap + README
├── tests/                # 15 modul pytest + conftest
├── install.sh            # cek/install dependensi (opsional)
├── start.sh              # cek & jalankan server lokal
├── run.py                # entrypoint Flask
├── requirements.txt
├── README-PROYEK.md      # README asli proyek (dipertahankan)
└── README.md / README.en.md
```

## Run Locally

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./start.sh --check
./start.sh
# open http://127.0.0.1:5000
python3 -m compileall -q app run.py tests
python3 -m pytest -q
```

## Security & Configuration

The app is for education only and runs locally on `127.0.0.1`; it performs no active scanning, packet capture, deauth, ARP spoofing, or real attacks. The runtime database `data/wifi_guardian.db`, Python caches, and `.pytest_cache` are excluded. The repository contains no API keys or credentials; the default Flask secret is generated randomly per process and can be set through `WIFI_GUARDIAN_SECRET_KEY`. The repository is **PRIVATE**.

## Download

- **Source code (zip / tar.gz):** open the [Releases](https://github.com/enphiliaa223-hub/wifi-guardian/releases) tab → latest release → download **Source code (zip)** or **Source code (tar.gz)**.
- **Clone the repository (requires an authorised GitHub account because the repo is PRIVATE):**
  ```bash
  git clone https://github.com/enphiliaa223-hub/wifi-guardian.git
  ```
- **Release asset:** each release includes a ready-to-download zip asset.

## Metadata

| Detail | Information |
|---|---|
| Created | 24 December 2026 (estimated from file metadata) |
| Backup snapshot | 27 December 2026 |
| Author | Muhammad Reinaldi ([@enphiliaa223-hub](https://github.com/enphiliaa223-hub)) |
| Status | Education project / local app (Stage 10 — final) |
| Visibility | Private |
| License | Not specified — contact the author before use |

---

<div align="center"><sub>Built by Muhammad Reinaldi · 27 December 2026</sub></div>

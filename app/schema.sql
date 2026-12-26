-- WiFi Guardian — schema SQLite versi 1
-- Semua tabel dibuat dengan IF NOT EXISTS agar inisialisasi aman diulang.
-- Tidak ada kredensial, kata sandi, token sesi, atau isi komunikasi pribadi
-- yang disimpan di schema ini.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

-- Pengaturan aplikasi (mode aktif, otorisasi subnet, status pemantauan).
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- Inventaris perangkat jaringan yang terlihat atau ditambahkan pengguna.
CREATE TABLE IF NOT EXISTS devices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_key TEXT NOT NULL UNIQUE,
    mac TEXT,
    ip TEXT,
    hostname TEXT,
    vendor TEXT,
    label TEXT,
    device_type TEXT NOT NULL DEFAULT 'unknown'
        CHECK (device_type IN (
            'unknown', 'router', 'computer', 'laptop', 'phone', 'tablet',
            'printer', 'tv', 'iot', 'server', 'guest'
        )),
    source TEXT NOT NULL DEFAULT 'manual'
        CHECK (source IN ('passive', 'active', 'manual')),
    status TEXT NOT NULL DEFAULT 'online'
        CHECK (status IN ('online', 'offline', 'unknown')),
    is_gateway INTEGER NOT NULL DEFAULT 0 CHECK (is_gateway IN (0, 1)),
    is_self INTEGER NOT NULL DEFAULT 0 CHECK (is_self IN (0, 1)),
    is_authorized INTEGER NOT NULL DEFAULT 1 CHECK (is_authorized IN (0, 1)),
    notes TEXT,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK (mac IS NOT NULL OR ip IS NOT NULL)
);

CREATE INDEX IF NOT EXISTS idx_devices_status ON devices(status);
CREATE INDEX IF NOT EXISTS idx_devices_type ON devices(device_type);
CREATE INDEX IF NOT EXISTS idx_devices_mac ON devices(mac);
CREATE INDEX IF NOT EXISTS idx_devices_ip ON devices(ip);

-- Riwayat peristiwa keamanan lokal (tanpa isi komunikasi privat).
CREATE TABLE IF NOT EXISTS security_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL CHECK (event_type IN (
        'mode_changed',
        'network_scope_authorized',
        'network_scope_revoked',
        'device_appeared',
        'device_disappeared',
        'device_updated',
        'device_removed',
        'interface_changed',
        'gateway_changed',
        'dns_changed',
        'connection_lost',
        'connection_restored',
        'security_warning',
        'report_generated'
    )),
    severity TEXT NOT NULL CHECK (severity IN ('info', 'warning', 'critical')),
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'system',
    related_device_id INTEGER REFERENCES devices(id) ON DELETE SET NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    acknowledged_at TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_created_at ON security_events(created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_events_type ON security_events(event_type);
CREATE INDEX IF NOT EXISTS idx_events_severity ON security_events(severity);
CREATE INDEX IF NOT EXISTS idx_events_acknowledged ON security_events(acknowledged_at);

-- Metadata laporan keamanan yang dihasilkan aplikasi.
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_type TEXT NOT NULL DEFAULT 'security_assessment'
        CHECK (report_type IN ('security_assessment', 'educational')),
    title TEXT NOT NULL,
    report_format TEXT NOT NULL CHECK (report_format IN ('html', 'pdf')),
    status TEXT NOT NULL DEFAULT 'generated'
        CHECK (status IN ('generated', 'failed')),
    summary TEXT,
    overall_score INTEGER
        CHECK (overall_score IS NULL OR (overall_score BETWEEN 0 AND 100)),
    file_name TEXT,
    generated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_reports_generated_at ON reports(generated_at DESC, id DESC);

-- Progres belajar per materi.
CREATE TABLE IF NOT EXISTS learning_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lesson_key TEXT NOT NULL UNIQUE,
    level INTEGER NOT NULL CHECK (level BETWEEN 1 AND 5),
    status TEXT NOT NULL CHECK (status IN ('in_progress', 'completed')),
    completed_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_progress_level ON learning_progress(level);
CREATE INDEX IF NOT EXISTS idx_progress_status ON learning_progress(status);

-- Hasil kuis; skor dan status lulus dihitung di server.
CREATE TABLE IF NOT EXISTS quiz_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_key TEXT NOT NULL,
    lesson_key TEXT,
    level INTEGER NOT NULL CHECK (level BETWEEN 1 AND 5),
    correct_count INTEGER NOT NULL CHECK (correct_count >= 0),
    total_count INTEGER NOT NULL CHECK (total_count > 0),
    score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100),
    passed INTEGER NOT NULL CHECK (passed IN (0, 1)),
    created_at TEXT NOT NULL,
    CHECK (correct_count <= total_count)
);

CREATE INDEX IF NOT EXISTS idx_quiz_results_quiz_key ON quiz_results(quiz_key);
CREATE INDEX IF NOT EXISTS idx_quiz_results_level ON quiz_results(level);
CREATE INDEX IF NOT EXISTS idx_quiz_results_created_at ON quiz_results(created_at DESC, id DESC);

-- Snapshot monitoring jaringan pasif (satu baris per kunci).
CREATE TABLE IF NOT EXISTS network_snapshots (
    snapshot_key TEXT PRIMARY KEY,
    snapshot_json TEXT NOT NULL DEFAULT '{}',
    captured_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_network_snapshots_updated_at
    ON network_snapshots(updated_at DESC);

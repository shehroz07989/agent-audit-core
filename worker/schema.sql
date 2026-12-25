CREATE TABLE IF NOT EXISTS audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT NOT NULL UNIQUE,
    payload_hash TEXT NOT NULL,
    prev_hash TEXT,
    claimed_count INTEGER NOT NULL CHECK (claimed_count >= 0),
    actual_count INTEGER NOT NULL CHECK (actual_count >= 0),
    verdict TEXT NOT NULL CHECK (
        verdict IN ('VERIFIED', 'CONFIRMED_FAILURE', 'PHANTOM_CLAIM', 'UNEXPECTED_WRITE')
    ),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

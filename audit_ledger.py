import sqlite3


def get_connection(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_ledger (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id TEXT NOT NULL,
            claimed_status TEXT NOT NULL,
            actual_records INTEGER NOT NULL DEFAULT 0,
            payload_hash TEXT NOT NULL,
            prev_hash TEXT,
            verdict TEXT NOT NULL
        );
        """
    )
    conn.commit()


if __name__ == "__main__":
    conn = get_connection("test_ledger.db")
    try:
        init_db(conn)
        mode = conn.execute("PRAGMA journal_mode;").fetchone()
        print("Journal mode:", mode)
    finally:
        conn.close()

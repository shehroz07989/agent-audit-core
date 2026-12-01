import hashlib
import json
import sqlite3
from typing import Any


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


def create_payload_hash(payload: Any) -> str:
    if payload is None:
        raise ValueError("payload cannot be None")
    try:
        sorted_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    except TypeError as exc:
        raise TypeError("payload must be JSON-serializable") from exc
    return hashlib.sha256(sorted_json.encode("utf-8")).hexdigest()


def create_row_hash(row: tuple[Any, ...]) -> str:
    if row is None:
        raise ValueError("row cannot be None")
    return create_payload_hash(list(row))


def append_ledger_entry(
    conn: sqlite3.Connection,
    request_id: str,
    claimed_status: str,
    actual_records: int,
    payload_hash: str,
    verdict: str,
) -> int:
    if not request_id or not payload_hash or not verdict:
        raise ValueError("request_id, payload_hash, and verdict are required")

    query = """
        SELECT id, request_id, claimed_status, actual_records, payload_hash, prev_hash, verdict
        FROM audit_ledger
        ORDER BY id DESC
        LIMIT 1;
    """
    fetched_data = conn.execute(query).fetchone()

    if fetched_data is None:
        prev_hash = None
    else:
        prev_hash = create_row_hash(fetched_data)

    cursor = conn.execute(
        """
        INSERT INTO audit_ledger (
            request_id,
            claimed_status,
            actual_records,
            payload_hash,
            prev_hash,
            verdict
        )
        VALUES (?, ?, ?, ?, ?, ?);
        """,
        (request_id, claimed_status, actual_records, payload_hash, prev_hash, verdict),
    )
    conn.commit()
    return cursor.lastrowid


if __name__ == "__main__":
    conn = get_connection("test_ledger.db")
    try:
        init_db(conn)
        sample_hash = create_payload_hash({"b": 2, "a": 1})
        print("Journal mode:", conn.execute("PRAGMA journal_mode;").fetchone())
        print("Sample payload hash:", sample_hash)
    finally:
        conn.close()

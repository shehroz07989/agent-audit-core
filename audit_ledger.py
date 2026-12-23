from contextlib import contextmanager
import hashlib
import json
import sqlite3
import time
from typing import Any

@contextmanager
def get_connection(db_path: str) :
    """Open a SQLite connection configured with WAL mode and close it on exit.

    Args: db_path (str) — path to SQLite database file or ":memory:".
    Returns: Yields an open sqlite3.Connection.
    Raises: sqlite3.Error if the connection or PRAGMA setup fails.
    """
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        yield conn
    finally:
        conn.close()


def init_db(conn: sqlite3.Connection) -> None:
    """Create the audit_ledger table if it does not already exist.

    Args: conn (sqlite3.Connection) — active SQLite connection.
    Returns: None.
    Raises: sqlite3.Error if table creation fails.
    """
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
    """Compute a deterministic SHA-256 hex digest of a JSON-serializable payload.

    Args: payload (Any) — non-None JSON-serializable value.
    Returns: 64-character lowercase SHA-256 hex string.
    Raises: ValueError if payload is None; TypeError if not JSON-serializable.
    """
    if payload is None:
        raise ValueError("payload cannot be None")
    try:
        sorted_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    except TypeError as exc:
        raise TypeError("payload must be JSON-serializable") from exc
    return hashlib.sha256(sorted_json.encode("utf-8")).hexdigest()


def create_row_hash(row: tuple[Any, ...]) -> str:
    """Internal helper: hash an audit_ledger row tuple for prev_hash chaining."""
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
    """Append a hash-chained row to audit_ledger linking to the previous row.

    Args: conn, request_id, claimed_status, actual_records, payload_hash, verdict.
    Returns: int — inserted row ID (lastrowid).
    Raises: ValueError if request_id, payload_hash, or verdict is empty; sqlite3.Error on DB error.
    """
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


def verify_ledger_chain(conn: sqlite3.Connection) -> dict[str, Any]:
    """Verify prev_hash linkage across all audit_ledger rows in ascending id order.

    Args: conn (sqlite3.Connection) — active SQLite connection.
    Returns: dict with keys {"valid": bool, "reason": str, "checked_rows": int}.
    Raises: sqlite3.Error if querying audit_ledger fails.
    """
    rows = conn.execute(
        """
        SELECT id, request_id, claimed_status, actual_records, payload_hash, prev_hash, verdict
        FROM audit_ledger
        ORDER BY id ASC;
        """
    ).fetchall()

    if not rows:
        return {"valid": True, "reason": "Ledger is empty", "checked_rows": 0}

    expected_prev_hash: str | None = None
    for checked_count, row in enumerate(rows, start=1):
        row_id = row[0]
        prev_hash = row[5]
        if prev_hash != expected_prev_hash:
            return {
                "valid": False,
                "reason": f"Chain broken at id={row_id}",
                "checked_rows": checked_count,
            }
        expected_prev_hash = create_row_hash(row)

    return {"valid": True, "reason": "Chain valid", "checked_rows": len(rows)}


class PhantomClaimError(Exception):
    pass


def assert_sink_reconciliation(claimed_status: str, actual_records: int) -> dict[str, Any]:
    """Compare an agent's claimed status against actual sink record counts.

    Args: claimed_status ("SUCCESS" | "FAILED"), actual_records (non-negative int).
    Returns: dict {"verdict": str, "claimed_status": str, "actual_records": int}.
    Raises: ValueError for invalid inputs; PhantomClaimError on claim/actual mismatch.
    """
    if claimed_status not in ("SUCCESS", "FAILED"):
        raise ValueError(f"Unsupported claimed_status: {claimed_status!r}")
    if actual_records < 0:
        raise ValueError("actual_records cannot be negative")

    if claimed_status == "SUCCESS" and actual_records == 0:
        raise PhantomClaimError(
            "PHANTOM_CLAIM: agent claimed SUCCESS but sink has 0 records"
        )
    if claimed_status == "FAILED" and actual_records > 0:
        raise PhantomClaimError(
            f"UNEXPECTED_WRITE: agent claimed FAILED but sink has {actual_records} records"
        )

    if claimed_status == "SUCCESS":
        return {
            "verdict": "VERIFIED",
            "claimed_status": claimed_status,
            "actual_records": actual_records,
        }

    return {
        "verdict": "CONFIRMED_FAILURE",
        "claimed_status": claimed_status,
        "actual_records": actual_records,
    }


class TransientError(Exception):
    pass


def run_with_retry(
    operation: Any,
    max_attempts: int = 3,
    base_delay: float = 1.0,
) -> Any:
    """Execute a callable with bounded exponential backoff on transient errors.

    Args: operation (callable), max_attempts (>= 1), base_delay (>= 0.0 seconds).
    Returns: Return value of operation().
    Raises: ValueError for invalid args; re-raises TransientError, TimeoutError, or fatal exceptions.
    """
    if max_attempts <= 0:
        raise ValueError("max_attempts must be at least 1")
    if base_delay < 0:
        raise ValueError("base_delay cannot be negative")

    for attempt in range(1, max_attempts + 1):
        try:
            return operation()
        except (TransientError, TimeoutError):
            if attempt == max_attempts:
                raise
            delay = base_delay * (2 ** (attempt - 1))
            time.sleep(delay)
        except Exception:
            raise





import hashlib
import json
import sqlite3
import time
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


def verify_ledger_chain(conn: sqlite3.Connection) -> dict[str, Any]:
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


if __name__ == "__main__":
    # Day 3 Verification
    print("Test 1:", assert_sink_reconciliation("SUCCESS", 1))
    print("Test 2:", assert_sink_reconciliation("FAILED", 0))

    try:
        assert_sink_reconciliation("FAILED", 1)
        print("FAIL: FAILED + 1 par PhantomClaimError aana chahiye tha")
    except PhantomClaimError as exc:
        print("PASS (FAILED, 1):", exc)

    try:
        assert_sink_reconciliation("SUCCESS", 0)
        print("FAIL: SUCCESS + 0 par PhantomClaimError aana chahiye tha")
    except PhantomClaimError as exc:
        print("PASS (SUCCESS, 0):", exc)

    try:
        assert_sink_reconciliation("HUSHS", 1)
        print("FAIL: HUSHS par ValueError aana chahiye tha")
    except ValueError as exc:
        print("PASS (HUSHS, 1):", exc)

    try:
        assert_sink_reconciliation("FAILED", -9)
        print("FAIL: -9 par ValueError aana chahiye tha")
    except ValueError as exc:
        print("PASS (FAILED, -9):", exc)

    # Day 4 Verification (Fake Operations Plumbing)
    state_1 = {"attempts": 0}

    def flaky_503() -> str:
        state_1["attempts"] += 1
        if state_1["attempts"] == 1:
            raise TransientError("HTTP 503")
        return "OK"

    res = run_with_retry(flaky_503, max_attempts=3, base_delay=0.01)
    assert res == "OK" and state_1["attempts"] == 2
    print("PASS (503 retry -> OK): attempts =", state_1["attempts"])

    state_2 = {"attempts": 0}

    def always_timeout() -> str:
        state_2["attempts"] += 1
        raise TimeoutError("timed out")

    try:
        run_with_retry(always_timeout, max_attempts=3, base_delay=0.01)
        print("FAIL: TimeoutError aana chahiye tha")
    except TimeoutError as exc:
        assert state_2["attempts"] == 3
        print("PASS (all 3 fail): attempts =", state_2["attempts"], "|", exc)

    state_3 = {"attempts": 0}

    def fatal_error() -> str:
        state_3["attempts"] += 1
        raise ValueError("401 bad key")

    try:
        run_with_retry(fatal_error, max_attempts=3, base_delay=0.01)
        print("FAIL: ValueError aana chahiye tha")
    except ValueError as exc:
        assert state_3["attempts"] == 1
        print("PASS (fatal immediate stop): attempts =", state_3["attempts"], "|", exc)

    try:
        run_with_retry(flaky_503, max_attempts=0, base_delay=0.01)
        print("FAIL: max_attempts=0 par ValueError aana chahiye tha")
    except ValueError as exc:
        print("PASS (max_attempts=0):", exc)





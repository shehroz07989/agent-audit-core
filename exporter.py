import json
import sqlite3
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from audit_ledger import (
    PhantomClaimError,
    append_ledger_entry,
    assert_sink_reconciliation,
    create_payload_hash,
)

DEFAULT_BASE_URL = "https://agent-audit-core.shehrozearshad07.workers.dev"


def _safe_parse_json(raw_text: str) -> dict[str, Any]:
    """Parse JSON text safely, handling empty strings and invalid JSON."""
    if not raw_text.strip():
        return {}
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        return {"ok": False, "error": raw_text}
    if isinstance(parsed, dict):
        return parsed
    return {"ok": False, "error": raw_text}


def _is_allowed_url(url: str) -> bool:
    """Allow HTTPS URLs plus localhost/127.0.0.1 HTTP for local testing."""
    return (
        url.startswith("https://")
        or url.startswith("http://localhost")
        or url.startswith("http://127.0.0.1")
    )


def post_json(url: str, data: dict[str, Any], api_key: str) -> tuple[int, dict[str, Any]]:
    """Send one JSON POST request with X-API-Key.

    Args: url (str), data (dict), api_key (str).
    Returns: tuple (status_code, response_dict). Returns status 0 on blocked URL or network error.
    Raises: None (handles HTTPError, URLError, TimeoutError, and OSError).
    """
    if not _is_allowed_url(url):
        return 0, {"ok": False, "error": "Only HTTPS URLs are allowed."}

    body = json.dumps(data).encode("utf-8")
    req = Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-API-Key": api_key,
            "User-Agent": "AgentSinkGuard/1.0",
        },
        method="POST",
    )
    try:
        with urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, _safe_parse_json(raw)
    except HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        return exc.code, _safe_parse_json(raw)
    except (URLError, TimeoutError, OSError) as exc:
        return 0, {"ok": False, "error": str(exc)}


def record_and_sync_event(
    conn: sqlite3.Connection,
    request_id: str,
    claimed_status: str,
    actual_records: int,
    payload: Any,
    api_key: str,
    base_url: str = DEFAULT_BASE_URL,
) -> dict[str, Any]:
    """Hash and check locally, save to SQLite, push to D1, and alert on mismatch.

    Args: conn, request_id, claimed_status, actual_records, payload, api_key, base_url.
    Returns: dict with local_row_id, verdict, cloud_synced, duplicate, and HTTP results.
    Raises: ValueError/TypeError on invalid inputs; sqlite3.Error on local DB failure.
    """
    base_url = base_url.rstrip("/")
    payload_hash = create_payload_hash(payload)

    try:
        result = assert_sink_reconciliation(claimed_status, actual_records)
        verdict = result["verdict"]
        is_mismatch = False
    except PhantomClaimError:
        verdict = "PHANTOM_CLAIM" if claimed_status == "SUCCESS" else "UNEXPECTED_WRITE"
        is_mismatch = True

    row_id = append_ledger_entry(
        conn, request_id, claimed_status, actual_records, payload_hash, verdict
    )
    prev_hash = conn.execute(
        "SELECT prev_hash FROM audit_ledger WHERE id = ?;", (row_id,)
    ).fetchone()[0]

    claimed_count = 1 if claimed_status == "SUCCESS" else 0
    ingest_payload = {
        "request_id": request_id,
        "payload_hash": payload_hash,
        "prev_hash": prev_hash,
        "claimed_count": claimed_count,
        "actual_count": actual_records,
        "verdict": verdict,
    }
    ingest_status, ingest_body = post_json(
        f"{base_url}/v1/events/ingest", ingest_payload, api_key
    )

    if ingest_status == 201:
        cloud_synced = True
        duplicate = False
    elif ingest_status == 409:
        cloud_synced = True
        duplicate = True
    else:
        cloud_synced = False
        duplicate = False

    alert_status = None
    alert_body = None
    if is_mismatch:
        assert_payload = {
            "request_id": request_id,
            "claimed_status": claimed_status,
            "actual_records": actual_records,
        }
        alert_status, alert_body = post_json(
            f"{base_url}/v1/sinks/assert", assert_payload, api_key
        )

    return {
        "request_id": request_id,
        "local_row_id": row_id,
        "verdict": verdict,
        "cloud_synced": cloud_synced,
        "duplicate": duplicate,
        "ingest_status": ingest_status,
        "ingest_body": ingest_body,
        "alert_status": alert_status,
        "alert_body": alert_body,
    }

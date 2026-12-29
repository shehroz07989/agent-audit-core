import io
import json
from urllib.error import HTTPError, URLError

import pytest

from audit_ledger import create_row_hash, get_connection, init_db
import exporter
from exporter import post_json, record_and_sync_event


class FakeResponse:
    def __init__(self, status: int, body: bytes):
        self.status = status
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        return False


# --- post_json Tests ---


def test_post_json_happy_path(monkeypatch):
    def fake_urlopen(req, timeout=10):
        assert req.method == "POST"
        assert req.get_header("X-api-key") == "test-key"
        assert req.get_header("Content-type") == "application/json"
        assert json.loads(req.data.decode("utf-8")) == {"request_id": "req-1"}
        return FakeResponse(201, b'{"ok": true, "id": 1}')

    monkeypatch.setattr(exporter, "urlopen", fake_urlopen)

    status, body = post_json(
        url="https://example.com/v1/events/ingest",
        data={"request_id": "req-1"},
        api_key="test-key",
    )

    assert status == 201
    assert body == {"ok": True, "id": 1}


def test_post_json_disallowed_url_scheme(monkeypatch):
    def fail_if_called(req, timeout=10):
        raise AssertionError("urlopen should not be called")

    monkeypatch.setattr(exporter, "urlopen", fail_if_called)

    status, body = post_json(
        url="http://example.com/v1/events/ingest",
        data={"request_id": "req-1"},
        api_key="test-key",
    )

    assert status == 0
    assert body == {"ok": False, "error": "Only HTTPS URLs are allowed."}


@pytest.mark.parametrize(
    "local_url",
    [
        "http://localhost:8787/v1/events/ingest",
        "http://127.0.0.1:8787/v1/events/ingest",
    ],
)
def test_post_json_allows_localhost_http(monkeypatch, local_url):
    def fake_urlopen(req, timeout=10):
        return FakeResponse(201, b'{"ok": true, "id": 2}')

    monkeypatch.setattr(exporter, "urlopen", fake_urlopen)

    status, body = post_json(
        url=local_url,
        data={"request_id": "req-local"},
        api_key="test-key",
    )

    assert status == 201
    assert body == {"ok": True, "id": 2}


def test_post_json_empty_200_response(monkeypatch):
    def fake_urlopen(req, timeout=10):
        return FakeResponse(200, b"")

    monkeypatch.setattr(exporter, "urlopen", fake_urlopen)

    status, body = post_json(
        url="https://example.com/v1/events/ingest",
        data={"request_id": "req-empty"},
        api_key="test-key",
    )

    assert status == 200
    assert body == {}


def test_post_json_http_error_plain_text(monkeypatch):
    def fake_urlopen(req, timeout=10):
        raise HTTPError(
            url=req.full_url,
            code=502,
            msg="Bad Gateway",
            hdrs=None,
            fp=io.BytesIO(b"Bad Gateway"),
        )

    monkeypatch.setattr(exporter, "urlopen", fake_urlopen)

    status, body = post_json(
        url="https://example.com/v1/events/ingest",
        data={"request_id": "req-502"},
        api_key="test-key",
    )

    assert status == 502
    assert body == {"ok": False, "error": "Bad Gateway"}


def test_post_json_http_error(monkeypatch):
    def fake_urlopen(req, timeout=10):
        raise HTTPError(
            url=req.full_url,
            code=401,
            msg="Unauthorized",
            hdrs=None,
            fp=io.BytesIO(b'{"ok": false, "error": "Unauthorized"}'),
        )

    monkeypatch.setattr(exporter, "urlopen", fake_urlopen)

    status, body = post_json(
        url="https://example.com/v1/events/ingest",
        data={"request_id": "req-1"},
        api_key="wrong-key",
    )

    assert status == 401
    assert body == {"ok": False, "error": "Unauthorized"}


def test_post_json_url_error(monkeypatch):
    def fake_urlopen(req, timeout=10):
        raise URLError("DNS lookup failed")

    monkeypatch.setattr(exporter, "urlopen", fake_urlopen)

    status, body = post_json(
        url="https://invalid.example.com/v1/events/ingest",
        data={"request_id": "req-1"},
        api_key="test-key",
    )

    assert status == 0
    assert body["ok"] is False
    assert "DNS lookup failed" in body["error"]


def test_post_json_timeout_error(monkeypatch):
    def fake_urlopen(req, timeout=10):
        raise TimeoutError("request timed out")

    monkeypatch.setattr(exporter, "urlopen", fake_urlopen)

    status, body = post_json(
        url="https://example.com/v1/events/ingest",
        data={"request_id": "req-1"},
        api_key="test-key",
    )

    assert status == 0
    assert body["ok"] is False
    assert "timed out" in body["error"]


def test_post_json_os_error(monkeypatch):
    def fake_urlopen(req, timeout=10):
        raise OSError("network unreachable")

    monkeypatch.setattr(exporter, "urlopen", fake_urlopen)

    status, body = post_json(
        url="https://example.com/v1/events/ingest",
        data={"request_id": "req-1"},
        api_key="test-key",
    )

    assert status == 0
    assert body["ok"] is False
    assert "network unreachable" in body["error"]


# --- record_and_sync_event Tests ---


def test_record_and_sync_happy_path_verified(monkeypatch):
    calls = []

    def fake_post(url, data, api_key):
        calls.append((url, data, api_key))
        return 201, {"ok": True, "id": 1}

    monkeypatch.setattr(exporter, "post_json", fake_post)

    with get_connection(":memory:") as conn:
        init_db(conn)
        res = record_and_sync_event(
            conn=conn,
            request_id="req-1",
            claimed_status="SUCCESS",
            actual_records=1,
            payload={"secret": "never-send"},
            api_key="test-key",
            base_url="https://example.com/",
        )
        rows = conn.execute("SELECT * FROM audit_ledger;").fetchall()

    assert len(rows) == 1
    assert rows[0][5] is None
    assert res["verdict"] == "VERIFIED"
    assert res["cloud_synced"] is True
    assert res["duplicate"] is False
    assert res["alert_status"] is None
    assert res["alert_body"] is None

    assert len(calls) == 1
    url, ingest_payload, _ = calls[0]
    assert url == "https://example.com/v1/events/ingest"
    assert set(ingest_payload.keys()) == {
        "request_id",
        "payload_hash",
        "prev_hash",
        "claimed_count",
        "actual_count",
        "verdict",
    }
    assert ingest_payload["prev_hash"] is None
    assert "never-send" not in json.dumps(ingest_payload)


def test_record_and_sync_hash_chain_links_second_row(monkeypatch):
    calls = []

    def fake_post(url, data, api_key):
        calls.append((url, data))
        return 201, {"ok": True}

    monkeypatch.setattr(exporter, "post_json", fake_post)

    with get_connection(":memory:") as conn:
        init_db(conn)
        record_and_sync_event(conn, "req-1", "SUCCESS", 1, {"a": 1}, "test-key", "https://example.com")
        row_1 = conn.execute("SELECT * FROM audit_ledger WHERE id = 1;").fetchone()
        record_and_sync_event(conn, "req-2", "SUCCESS", 2, {"a": 2}, "test-key", "https://example.com")

    assert calls[1][1]["prev_hash"] == create_row_hash(row_1)


def test_record_and_sync_phantom_claim_sends_alert(monkeypatch):
    calls = []

    def fake_post(url, data, api_key):
        calls.append((url, data))
        if url.endswith("/v1/sinks/assert"):
            return 409, {"ok": False, "verdict": "PHANTOM_CLAIM", "alert_sent": True}
        return 201, {"ok": True}

    monkeypatch.setattr(exporter, "post_json", fake_post)

    with get_connection(":memory:") as conn:
        init_db(conn)
        res = record_and_sync_event(
            conn, "req-p", "SUCCESS", 0, {"p": 1}, "test-key", "https://example.com"
        )
        rows = conn.execute("SELECT * FROM audit_ledger;").fetchall()

    assert len(rows) == 1
    assert res["verdict"] == "PHANTOM_CLAIM"
    assert res["alert_status"] == 409
    assert res["alert_body"]["alert_sent"] is True
    assert len(calls) == 2
    assert calls[0][0].endswith("/v1/events/ingest")
    assert calls[0][1]["claimed_count"] == 1
    assert calls[1][0].endswith("/v1/sinks/assert")
    assert calls[1][1] == {
        "request_id": "req-p",
        "claimed_status": "SUCCESS",
        "actual_records": 0,
    }


def test_record_and_sync_unexpected_write_sends_alert(monkeypatch):
    calls = []

    def fake_post(url, data, api_key):
        calls.append((url, data))
        if url.endswith("/v1/sinks/assert"):
            return 409, {"ok": False, "verdict": "UNEXPECTED_WRITE", "alert_sent": True}
        return 201, {"ok": True}

    monkeypatch.setattr(exporter, "post_json", fake_post)

    with get_connection(":memory:") as conn:
        init_db(conn)
        res = record_and_sync_event(
            conn, "req-u", "FAILED", 3, {"u": 1}, "test-key", "https://example.com"
        )

    assert res["verdict"] == "UNEXPECTED_WRITE"
    assert len(calls) == 2
    assert calls[0][1]["claimed_count"] == 0
    assert calls[1][0].endswith("/v1/sinks/assert")


def test_record_and_sync_duplicate_409(monkeypatch):
    def fake_post(url, data, api_key):
        return 409, {"ok": False, "error": "Duplicate request_id"}

    monkeypatch.setattr(exporter, "post_json", fake_post)

    with get_connection(":memory:") as conn:
        init_db(conn)
        res = record_and_sync_event(
            conn, "req-dup", "SUCCESS", 1, {"x": 1}, "test-key", "https://example.com"
        )

    assert res["cloud_synced"] is True
    assert res["duplicate"] is True


@pytest.mark.parametrize("error_status", [500, 0])
def test_record_and_sync_error_still_saves_locally(monkeypatch, error_status):
    def fake_post(url, data, api_key):
        return error_status, {"ok": False, "error": "failed"}

    monkeypatch.setattr(exporter, "post_json", fake_post)

    with get_connection(":memory:") as conn:
        init_db(conn)
        res = record_and_sync_event(
            conn, "req-err", "SUCCESS", 1, {"x": 1}, "test-key", "https://example.com"
        )
        rows = conn.execute("SELECT * FROM audit_ledger;").fetchall()

    assert len(rows) == 1
    assert res["cloud_synced"] is False
    assert res["duplicate"] is False


@pytest.mark.parametrize("bad_status, bad_actual", [("UNKNOWN", 1), ("SUCCESS", -1)])
def test_record_and_sync_invalid_input_fails_fast(monkeypatch, bad_status, bad_actual):
    calls = []

    def fail_if_called(url, data, api_key):
        calls.append((url, data))
        raise AssertionError("post_json should not be called")

    monkeypatch.setattr(exporter, "post_json", fail_if_called)

    with get_connection(":memory:") as conn:
        init_db(conn)
        with pytest.raises(ValueError):
            record_and_sync_event(
                conn, "req-bad", bad_status, bad_actual, {"x": 1}, "test-key", "https://example.com"
            )
        rows = conn.execute("SELECT * FROM audit_ledger;").fetchall()

    assert len(rows) == 0
    assert len(calls) == 0

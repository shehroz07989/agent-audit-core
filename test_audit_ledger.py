import time

import pytest

from audit_ledger import (
    PhantomClaimError,
    TransientError,
    append_ledger_entry,
    assert_sink_reconciliation,
    create_payload_hash,
    create_row_hash,
    get_connection,
    init_db,
    run_with_retry,
    verify_ledger_chain,
)


# --- 1. Payload Hashing ---


def test_same_data_different_key_order_gives_same_hash():
    d1 = {"a": 1, "b": 2}
    d2 = {"b": 2, "a": 1}
    assert create_payload_hash(d1) == create_payload_hash(d2)


def test_different_data_gives_different_hash():
    d1 = {"a": 1}
    d2 = {"a": 2}
    assert create_payload_hash(d1) != create_payload_hash(d2)


def test_none_payload_raises_value_error():
    with pytest.raises(ValueError):
        create_payload_hash(None)


def test_non_json_payload_raises_type_error():
    # Python set cannot be converted to JSON
    with pytest.raises(TypeError):
        create_payload_hash({1, 2})


# --- 2. Ledger Append & Chaining ---


def test_append_rejects_empty_fields():
    with get_connection(":memory:") as conn:
        init_db(conn)
        with pytest.raises(ValueError):
            append_ledger_entry(conn, "", "SUCCESS", 1, "hash_1", "VERIFIED")


def test_append_first_row_prev_hash_is_none():
    with get_connection(":memory:") as conn:
        init_db(conn)
        row_id = append_ledger_entry(conn, "req_1", "SUCCESS", 1, "hash_1", "VERIFIED")
        row = conn.execute("SELECT * FROM audit_ledger WHERE id = ?;", (row_id,)).fetchone()
        assert row_id == 1
        assert row[5] is None


def test_append_second_row_links_to_first():
    with get_connection(":memory:") as conn:
        init_db(conn)
        id_1 = append_ledger_entry(conn, "req_1", "SUCCESS", 1, "hash_1", "VERIFIED")
        id_2 = append_ledger_entry(conn, "req_2", "SUCCESS", 2, "hash_2", "VERIFIED")
        row_1 = conn.execute("SELECT * FROM audit_ledger WHERE id = ?;", (id_1,)).fetchone()
        row_2 = conn.execute("SELECT * FROM audit_ledger WHERE id = ?;", (id_2,)).fetchone()
        assert id_2 == 2
        assert row_2[5] == create_row_hash(row_1)


# --- 3. Hash-Chain Verification ---


def test_verify_empty_ledger():
    with get_connection(":memory:") as conn:
        init_db(conn)
        result = verify_ledger_chain(conn)
        assert result["valid"] is True
        assert result["checked_rows"] == 0


def test_verify_valid_chain():
    with get_connection(":memory:") as conn:
        init_db(conn)
        append_ledger_entry(conn, "req_1", "SUCCESS", 1, "hash_1", "VERIFIED")
        append_ledger_entry(conn, "req_2", "SUCCESS", 2, "hash_2", "VERIFIED")
        result = verify_ledger_chain(conn)
        assert result["valid"] is True
        assert result["checked_rows"] == 2


def test_verify_detects_tampered_row():
    with get_connection(":memory:") as conn:
        init_db(conn)
        id_1 = append_ledger_entry(conn, "req_1", "SUCCESS", 0, "hash_1", "MISMATCH")
        append_ledger_entry(conn, "req_2", "SUCCESS", 2, "hash_2", "VERIFIED")
        # Tamper Row 1 actual_records without touching payload_hash
        conn.execute("UPDATE audit_ledger SET actual_records = 5 WHERE id = ?;", (id_1,))
        conn.commit()
        result = verify_ledger_chain(conn)
        assert result["valid"] is False
        assert result["checked_rows"] == 2
        assert "Chain broken" in result["reason"]


# --- 4. Sink Reconciliation ---


def test_reconcile_rejects_invalid_status():
    with pytest.raises(ValueError):
        assert_sink_reconciliation("PENDING", 1)


def test_reconcile_rejects_negative_records():
    with pytest.raises(ValueError):
        assert_sink_reconciliation("SUCCESS", -1)


def test_reconcile_detects_phantom_claim():
    with pytest.raises(PhantomClaimError):
        assert_sink_reconciliation("SUCCESS", 0)


def test_reconcile_detects_unexpected_write():
    with pytest.raises(PhantomClaimError):
        assert_sink_reconciliation("FAILED", 1)


def test_reconcile_verified_success():
    result = assert_sink_reconciliation("SUCCESS", 5)
    assert result["verdict"] == "VERIFIED"
    assert result["claimed_status"] == "SUCCESS"
    assert result["actual_records"] == 5


def test_reconcile_confirmed_failure():
    result = assert_sink_reconciliation("FAILED", 0)
    assert result["verdict"] == "CONFIRMED_FAILURE"
    assert result["claimed_status"] == "FAILED"
    assert result["actual_records"] == 0


# --- 5. Bounded Retry ---


def test_retry_rejects_invalid_max_attempts():
    with pytest.raises(ValueError):
        run_with_retry(lambda: "OK", max_attempts=0, base_delay=0.0)


def test_retry_rejects_negative_base_delay():
    with pytest.raises(ValueError):
        run_with_retry(lambda: "OK", max_attempts=3, base_delay=-0.1)


def test_retry_succeeds_on_first_attempt():
    calls = {"count": 0}

    def op():
        calls["count"] += 1
        return "OK"

    assert run_with_retry(op, max_attempts=3, base_delay=0.0) == "OK"
    assert calls["count"] == 1


def test_retry_recovers_on_last_attempt():
    calls = {"count": 0}

    def op():
        calls["count"] += 1
        if calls["count"] < 3:
            raise TransientError("503")
        return "OK"

    assert run_with_retry(op, max_attempts=3, base_delay=0.0) == "OK"
    assert calls["count"] == 3


def test_retry_raises_when_retries_exhausted():
    calls = {"count": 0}

    def op():
        calls["count"] += 1
        raise TimeoutError("timed out")

    with pytest.raises(TimeoutError):
        run_with_retry(op, max_attempts=3, base_delay=0.0)
    assert calls["count"] == 3


def test_retry_stops_immediately_on_fatal_error():
    calls = {"count": 0}

    def op():
        calls["count"] += 1
        raise RuntimeError("fatal")

    with pytest.raises(RuntimeError):
        run_with_retry(op, max_attempts=3, base_delay=0.0)
    assert calls["count"] == 1


def test_retry_exponential_backoff_delays(monkeypatch):
    delays = []

    def fake_sleep(seconds):
        delays.append(seconds)

    monkeypatch.setattr(time, "sleep", fake_sleep)

    def always_fail():
        raise TransientError("503")

    with pytest.raises(TransientError):
        run_with_retry(always_fail, max_attempts=3, base_delay=1.0)

    assert delays == [1.0, 2.0]






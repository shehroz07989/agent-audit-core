import pytest

from audit_ledger import (
    append_ledger_entry,
    create_payload_hash,
    create_row_hash,
    get_connection,
    init_db,
)


def test_append_rejects_empty_fields():
    conn = get_connection(":memory:")
    init_db(conn)
    with pytest.raises(ValueError):
        append_ledger_entry(conn, "", "SUCCESS", 1, "hash_1", "VERIFIED")
    conn.close()


def test_append_first_row_prev_hash_is_none():
    conn = get_connection(":memory:")
    init_db(conn)
    row_id = append_ledger_entry(conn, "req_1", "SUCCESS", 1, "hash_1", "VERIFIED")
    row = conn.execute("SELECT * FROM audit_ledger WHERE id = ?;", (row_id,)).fetchone()
    assert row_id == 1
    assert row[5] is None
    conn.close()


def test_append_second_row_links_to_first():
    conn = get_connection(":memory:")
    init_db(conn)
    id_1 = append_ledger_entry(conn, "req_1", "SUCCESS", 1, "hash_1", "VERIFIED")
    id_2 = append_ledger_entry(conn, "req_2", "SUCCESS", 2, "hash_2", "VERIFIED")
    row_1 = conn.execute("SELECT * FROM audit_ledger WHERE id = ?;", (id_1,)).fetchone()
    row_2 = conn.execute("SELECT * FROM audit_ledger WHERE id = ?;", (id_2,)).fetchone()
    assert id_2 == 2
    assert row_2[5] == create_row_hash(row_1)
    conn.close()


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



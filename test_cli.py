import json

import pytest

from audit_ledger import append_ledger_entry, get_connection, init_db
from cli import handle_export_pack, handle_pin, handle_reconcile, handle_verify, main


# --- 1. handle_verify Tests ---


def test_verify_happy_path(tmp_path, capsys):
    (tmp_path / "mcp.json").write_text(
        json.dumps({"tools": {"read_invoice": {"type": "object"}}}),
        encoding="utf-8",
    )
    assert handle_pin(str(tmp_path)) == 0
    capsys.readouterr()

    assert handle_verify(str(tmp_path)) == 0
    assert "OK" in capsys.readouterr().out


def test_verify_missing_folder(tmp_path, capsys):
    assert handle_verify(str(tmp_path / "missing")) == 1
    assert "directory not found" in capsys.readouterr().out


def test_verify_missing_mcp_json_oserror(tmp_path):
    # OSError (FileNotFoundError) from load_mcp_config
    assert handle_verify(str(tmp_path)) == 1


def test_verify_invalid_pins_json_valueerror(tmp_path):
    # ValueError (JSONDecodeError) from load_pins
    (tmp_path / "mcp.json").write_text(
        json.dumps({"tools": {"read_invoice": {"type": "object"}}}),
        encoding="utf-8",
    )
    (tmp_path / "mcp_pins.json").write_text("{bad json", encoding="utf-8")
    assert handle_verify(str(tmp_path)) == 1


def test_verify_invalid_pin_structure_valueerror(tmp_path):
    # ValueError from validate_pin_structure
    (tmp_path / "mcp.json").write_text(
        json.dumps({"tools": {"read_invoice": {"type": "object"}}}),
        encoding="utf-8",
    )
    (tmp_path / "mcp_pins.json").write_text(
        json.dumps({"read_invoice": 123}), encoding="utf-8"
    )
    assert handle_verify(str(tmp_path)) == 1


def test_verify_empty_tools_valueerror(tmp_path):
    # ValueError from pin_tool_schemas
    (tmp_path / "mcp.json").write_text(json.dumps({"tools": {}}), encoding="utf-8")
    (tmp_path / "mcp_pins.json").write_text(json.dumps({"a": "h1"}), encoding="utf-8")
    assert handle_verify(str(tmp_path)) == 1


def test_verify_pin_mismatch_prints_alert(tmp_path, capsys):
    (tmp_path / "mcp.json").write_text(
        json.dumps({"tools": {"read_invoice": {"type": "object"}}}),
        encoding="utf-8",
    )
    assert handle_pin(str(tmp_path)) == 0
    capsys.readouterr()

    (tmp_path / "mcp.json").write_text(
        json.dumps({"tools": {"read_invoice": {"type": "string"}}}),
        encoding="utf-8",
    )
    assert handle_verify(str(tmp_path)) == 1
    out = capsys.readouterr().out
    assert "ALERT" in out
    assert "read_invoice" in out


# --- 2. handle_pin Tests ---


def test_pin_happy_path(tmp_path, capsys):
    (tmp_path / "mcp.json").write_text(
        json.dumps({"tools": {"read_invoice": {"type": "object"}}}),
        encoding="utf-8",
    )
    assert handle_pin(str(tmp_path)) == 0
    assert (tmp_path / "mcp_pins.json").is_file()
    assert "Pinned 1 tools" in capsys.readouterr().out


def test_pin_invalid_path(tmp_path, capsys):
    assert handle_pin(str(tmp_path / "missing")) == 1
    assert "directory not found" in capsys.readouterr().out


def test_pin_existing_without_force_refuses(tmp_path, capsys):
    (tmp_path / "mcp.json").write_text(
        json.dumps({"tools": {"read_invoice": {"type": "object"}}}),
        encoding="utf-8",
    )
    assert handle_pin(str(tmp_path)) == 0
    capsys.readouterr()

    assert handle_pin(str(tmp_path), force=False) == 1
    assert "use --force" in capsys.readouterr().out.lower()


def test_pin_overwrite_with_force(tmp_path):
    (tmp_path / "mcp.json").write_text(
        json.dumps({"tools": {"read_invoice": {"type": "object"}}}),
        encoding="utf-8",
    )
    assert handle_pin(str(tmp_path)) == 0
    old_pins = (tmp_path / "mcp_pins.json").read_text(encoding="utf-8")

    (tmp_path / "mcp.json").write_text(
        json.dumps({"tools": {"read_invoice": {"type": "string"}}}),
        encoding="utf-8",
    )
    assert handle_pin(str(tmp_path), force=True) == 0
    new_pins = (tmp_path / "mcp_pins.json").read_text(encoding="utf-8")
    assert new_pins != old_pins


def test_pin_missing_mcp_json_oserror(tmp_path):
    assert handle_pin(str(tmp_path)) == 1


def test_pin_empty_tools_valueerror(tmp_path):
    (tmp_path / "mcp.json").write_text(json.dumps({"tools": {}}), encoding="utf-8")
    assert handle_pin(str(tmp_path)) == 1


def test_pin_save_directory_oserror(tmp_path):
    # Making mcp_pins.json a folder triggers ValueError/OSError in save_pins
    (tmp_path / "mcp.json").write_text(
        json.dumps({"tools": {"read_invoice": {"type": "object"}}}),
        encoding="utf-8",
    )
    (tmp_path / "mcp_pins.json").mkdir()
    assert handle_pin(str(tmp_path), force=True) == 1


# --- 3. CLI Parser ---


def test_cli_missing_dir_exits_with_2():
    with pytest.raises(SystemExit) as exc:
        main(["verify"])
    assert exc.value.code == 2


# --- handle_reconcile ---


def test_handle_reconcile_happy_path(capsys):
    exit_code = handle_reconcile("SUCCESS", 5)
    out = capsys.readouterr().out

    assert exit_code == 0
    assert "OK:" in out


def test_handle_reconcile_phantom_claim_error(capsys):
    exit_code = handle_reconcile("SUCCESS", 0)
    out = capsys.readouterr().out

    assert exit_code == 1
    assert "Error:" in out


def test_handle_reconcile_invalid_input_error(capsys):
    exit_code = handle_reconcile("PENDING", 1)
    out = capsys.readouterr().out

    assert exit_code == 1
    assert "Error:" in out


def test_cli_reconcile_missing_args_exits_with_2():
    with pytest.raises(SystemExit) as exc:
        main(["reconcile"])
    assert exc.value.code == 2


def test_handle_reconcile_valid_match_with_db(tmp_path, capsys):
    db_file = tmp_path / "ledger.db"
    exit_code = handle_reconcile(
        "SUCCESS",
        5,
        db_path=str(db_file),
        request_id="req-valid",
    )
    out = capsys.readouterr().out

    assert exit_code == 0
    assert "OK: VERIFIED" in out
    assert db_file.exists() is True

    with get_connection(str(db_file)) as conn:
        rows = conn.execute(
            "SELECT request_id, claimed_status, actual_records, verdict FROM audit_ledger"
        ).fetchall()

    assert len(rows) == 1
    assert rows[0] == ("req-valid", "SUCCESS", 5, "VERIFIED")


def test_handle_reconcile_phantom_claim_with_db(tmp_path, capsys):
    db_file = tmp_path / "ledger.db"
    exit_code = handle_reconcile(
        "SUCCESS",
        0,
        db_path=str(db_file),
        request_id="req-phantom",
    )
    out = capsys.readouterr().out

    assert exit_code == 1
    assert "Error:" in out
    assert db_file.exists() is True

    with get_connection(str(db_file)) as conn:
        rows = conn.execute(
            "SELECT claimed_status, actual_records, verdict FROM audit_ledger"
        ).fetchall()

    assert len(rows) == 1
    assert rows[0] == ("SUCCESS", 0, "PHANTOM_CLAIM")


@pytest.mark.parametrize("bad_db", ["", "   "])
def test_handle_reconcile_empty_db_path(tmp_path, monkeypatch, capsys, bad_db):
    monkeypatch.chdir(tmp_path)
    exit_code = handle_reconcile("SUCCESS", 5, db_path=bad_db)
    out = capsys.readouterr().out

    assert exit_code == 1
    assert "Error: db_path cannot be empty" in out
    assert list(tmp_path.glob("*.db")) == []


def test_handle_reconcile_invalid_input_does_not_touch_db(tmp_path, capsys):
    db_file = tmp_path / "ledger.db"
    exit_code = handle_reconcile("SUCCESS", -1, db_path=str(db_file))
    out = capsys.readouterr().out

    assert exit_code == 1
    assert "Error:" in out
    assert db_file.exists() is False


# --- handle_export_pack ---


def test_export_pack_happy_path_via_main(tmp_path, capsys):
    db_file = tmp_path / "ledger.db"
    out_file = tmp_path / "pack.json"
    with get_connection(str(db_file)) as conn:
        init_db(conn)
        append_ledger_entry(conn, "req-1", "SUCCESS", 3, "hash-1", "VERIFIED")

    exit_code = main(["export-pack", "--db", str(db_file), "--out", str(out_file)])
    out = capsys.readouterr().out

    assert exit_code == 0
    assert "OK:" in out
    assert out_file.is_file() is True

    data = json.loads(out_file.read_text(encoding="utf-8"))
    assert data["valid"] is True
    assert data["checked_rows"] == 1


def test_export_pack_tampered_ledger(tmp_path, capsys):
    db_file = tmp_path / "ledger.db"
    out_file = tmp_path / "pack.json"
    with get_connection(str(db_file)) as conn:
        init_db(conn)
        row_id = append_ledger_entry(
            conn=conn,
            request_id="req-1",
            claimed_status="SUCCESS",
            actual_records=0,
            payload_hash="hash-1",
            verdict="PHANTOM_CLAIM",
        )
        append_ledger_entry(
            conn=conn,
            request_id="req-2",
            claimed_status="SUCCESS",
            actual_records=2,
            payload_hash="hash-2",
            verdict="VERIFIED",
        )
        conn.execute("UPDATE audit_ledger SET actual_records = 5 WHERE id = ?;", (row_id,))
        conn.commit()

    exit_code = handle_export_pack(db_path=str(db_file), out=str(out_file))
    out = capsys.readouterr().out

    assert exit_code == 1
    assert "ALERT:" in out
    assert out_file.exists() is False


def test_export_pack_corrupt_db(tmp_path, capsys):
    db_file = tmp_path / "corrupt.db"
    out_file = tmp_path / "pack.json"
    db_file.write_text("not a valid sqlite database", encoding="utf-8")

    exit_code = handle_export_pack(str(db_file), str(out_file))
    out = capsys.readouterr().out

    assert exit_code == 1
    assert "Error:" in out
    assert out_file.exists() is False


@pytest.mark.parametrize(
    "bad_db, bad_out",
    [
        ("", "out.json"),
        ("   ", "out.json"),
        ("in.db", ""),
        ("in.db", "   "),
    ],
)
def test_export_pack_empty_or_whitespace_inputs(bad_db, bad_out):
    assert handle_export_pack(bad_db, bad_out) == 1


def test_export_pack_missing_db_or_directory(tmp_path):
    out_file = tmp_path / "pack.json"
    missing_db = tmp_path / "missing.db"

    assert handle_export_pack(str(missing_db), str(out_file)) == 1
    assert handle_export_pack(str(tmp_path), str(out_file)) == 1


def test_export_pack_empty_zero_byte_db(tmp_path):
    db_file = tmp_path / "empty.db"
    out_file = tmp_path / "pack.json"
    db_file.write_bytes(b"")

    assert handle_export_pack(str(db_file), str(out_file)) == 1


def test_export_pack_missing_output_parent_folder(tmp_path):
    db_file = tmp_path / "ledger.db"
    out_file = tmp_path / "missing_folder" / "pack.json"
    with get_connection(str(db_file)) as conn:
        init_db(conn)

    assert handle_export_pack(str(db_file), str(out_file)) == 1


def test_export_pack_output_already_exists(tmp_path):
    db_file = tmp_path / "ledger.db"
    with get_connection(str(db_file)) as conn:
        init_db(conn)

    existing_file = tmp_path / "existing.json"
    existing_file.write_text("original", encoding="utf-8")
    existing_dir = tmp_path / "existing_dir"
    existing_dir.mkdir()

    assert handle_export_pack(str(db_file), str(existing_file)) == 1
    assert existing_file.read_text(encoding="utf-8") == "original"
    assert handle_export_pack(str(db_file), str(existing_dir)) == 1

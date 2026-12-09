import json

import pytest

from audit_ledger import create_payload_hash
from mcp_pin import load_mcp_config, pin_tool_schemas, save_pins


# --- 1. Load MCP Config ---


def test_load_rejects_empty_path():
    with pytest.raises(ValueError):
        load_mcp_config("")


def test_load_rejects_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_mcp_config(tmp_path / "missing.json")


def test_load_valid_mcp_config(tmp_path):
    sample = {"tools": {"read_invoice": {"description": "Read invoice"}}}
    file_path = tmp_path / "mcp.json"
    file_path.write_text(json.dumps(sample), encoding="utf-8")

    assert load_mcp_config(file_path) == sample


def test_load_rejects_bad_utf8_encoding(tmp_path):
    file_path = tmp_path / "bad_bytes.json"
    file_path.write_bytes(b"\xff\xfe\x00")

    with pytest.raises(ValueError):
        load_mcp_config(file_path)


def test_load_rejects_invalid_json(tmp_path):
    file_path = tmp_path / "broken.json"
    file_path.write_text("{not valid json", encoding="utf-8")

    with pytest.raises(ValueError):
        load_mcp_config(file_path)


def test_load_rejects_non_dict_json(tmp_path):
    file_path = tmp_path / "list.json"
    file_path.write_text("[1, 2, 3]", encoding="utf-8")

    with pytest.raises(ValueError):
        load_mcp_config(file_path)


# --- 2. Pin Tool Schemas ---


def test_pin_rejects_non_dict_config():
    with pytest.raises(ValueError):
        pin_tool_schemas(["not", "a", "dict"])


def test_pin_rejects_missing_tools_key():
    with pytest.raises(ValueError):
        pin_tool_schemas({"other": {}})


def test_pin_rejects_non_dict_tools():
    with pytest.raises(ValueError):
        pin_tool_schemas({"tools": ["read_invoice"]})


def test_pin_rejects_empty_tools():
    with pytest.raises(ValueError):
        pin_tool_schemas({"tools": {}})


def test_pin_returns_per_tool_hashes():
    schema_a = {"description": "Read invoice", "type": "object"}
    schema_b = {"description": "Send email", "type": "object"}
    pins = pin_tool_schemas({"tools": {"read_invoice": schema_a, "send_email": schema_b}})

    assert isinstance(pins, dict)
    assert pins["read_invoice"] == create_payload_hash(schema_a)
    assert pins["send_email"] == create_payload_hash(schema_b)


# --- 3. Save Pins ---


def test_save_rejects_non_dict_pins(tmp_path):
    with pytest.raises(ValueError):
        save_pins(["not", "a", "dict"], tmp_path / "pins.json")


def test_save_rejects_empty_pins(tmp_path):
    with pytest.raises(ValueError):
        save_pins({}, tmp_path / "pins.json")


def test_save_rejects_empty_file_path():
    with pytest.raises(ValueError):
        save_pins({"read_invoice": "abc123"}, "")


def test_save_rejects_directory_path(tmp_path):
    with pytest.raises(ValueError):
        save_pins({"read_invoice": "abc123"}, tmp_path)


def test_save_rejects_non_json_pins(tmp_path):
    # Python set inside dict cannot be converted to JSON
    with pytest.raises(TypeError):
        save_pins({"read_invoice": {1, 2}}, tmp_path / "pins.json")


def test_save_creates_parent_folder_and_writes_json(tmp_path):
    pins = {"read_invoice": "hash_a", "send_email": "hash_b"}
    out_file = tmp_path / "nested" / "mcp_pins.json"

    save_pins(pins, out_file)

    assert out_file.is_file()
    assert json.loads(out_file.read_text(encoding="utf-8")) == pins

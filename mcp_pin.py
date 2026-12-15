import json
from pathlib import Path
from typing import Any

from audit_ledger import create_payload_hash


def load_mcp_config(file_path: str | Path) -> dict[str, Any]:
    if not file_path:
        raise ValueError("file_path cannot be empty")
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"MCP config not found: {path}")

    try:
        raw_text = path.read_text(encoding="utf-8")
        json_file = json.loads(raw_text)
    except UnicodeDecodeError as exc:
        raise ValueError("file read encoding error") from exc
    except json.JSONDecodeError as exc:
        raise ValueError("file content is not valid json") from exc

    if not isinstance(json_file, dict):
        raise ValueError("MCP config must be a JSON object")
    return json_file


def pin_tool_schemas(mcp_config: dict[str, Any]) -> dict[str, str]:
    pins: dict[str, str] = {}
    if not isinstance(mcp_config, dict):
        raise ValueError("'mcp_config' must be a dict")
    if "tools" not in mcp_config:
        raise ValueError("mcp_config must contain 'tools'")
    if not isinstance(mcp_config["tools"], dict):
        raise ValueError("mcp_config must contain 'tools' as a dict")
    if not mcp_config["tools"]:
        raise ValueError("'tools' is empty")
    for tool_name, tool_value in mcp_config["tools"].items():
        hashed_value = create_payload_hash(tool_value)
        pins[tool_name] = hashed_value
    return pins


def save_pins(pins: dict[str, str], file_path: str | Path) -> None:
    if not isinstance(pins, dict):
        raise ValueError("pins must be a dict")
    if not pins:
        raise ValueError("pins cannot be empty")
    if not file_path:
        raise ValueError("file_path cannot be empty")

    path = Path(file_path)
    if path.is_dir():
        raise ValueError(f"file_path is a directory, not a file: {path}")

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        json_text = json.dumps(pins, indent=2, sort_keys=True)
    except TypeError as exc:
        raise TypeError("pins cannot be converted to JSON") from exc

    path.write_text(json_text, encoding="utf-8")


def validate_pin_structure(pins: dict[str, str]) -> dict[str, str]:
    if not isinstance(pins, dict):
        raise ValueError("pins_must_be_dict")
    for key, value in pins.items():
        if not isinstance(key, str) or not key.strip():
            raise ValueError("pin_key_must_be_non_empty_str")
        if not isinstance(value, str) or not value.strip():
            raise ValueError("pin_value_must_be_non_empty_str")
    return pins


def load_pins(path: str | Path) -> Any:
    path = Path(path)

    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Pins file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise json.JSONDecodeError(
            f"Invalid JSON in pins file: {path}",
            exc.doc,
            exc.pos,
        ) from exc

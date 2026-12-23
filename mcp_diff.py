from typing import Any


def diff_mcp_pins(
    current_pins: dict[str, str],
    saved_pins: dict[str, str],
) -> dict[str, Any]:
    """Compare current tool hashes against saved pins to detect drift.

    Args: current_pins (dict[str, str]), saved_pins (dict[str, str]).
    Returns: dict {"matched": bool, "changes": {"added": [...], "modified": [...], "deleted": [...]}}.
    Raises: ValueError if either input is not a dict.
    """
    if not isinstance(current_pins, dict) or not isinstance(saved_pins, dict):
        raise ValueError("current_pins and saved_pins must be dicts")

    changes: dict[str, list[str]] = {
        "added": [],
        "modified": [],
        "deleted": [],
    }

    for tool_name, current_hash in current_pins.items():
        if tool_name not in saved_pins:
            changes["added"].append(tool_name)
        else:
            saved_hash = saved_pins[tool_name]
            if current_hash != saved_hash:
                changes["modified"].append(tool_name)

    for tool_name in saved_pins:
        if tool_name not in current_pins:
            changes["deleted"].append(tool_name)

    matched = not any(changes.values())
    return {
        "matched": matched,
        "changes": changes,
    }

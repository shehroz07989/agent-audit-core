import argparse
from pathlib import Path

from mcp_diff import diff_mcp_pins
from mcp_pin import load_mcp_config, load_pins, pin_tool_schemas, validate_pin_structure


def handle_verify(target_dir: str) -> int:
    folder = Path(target_dir)
    if not folder.is_dir():
        print(f"Error: directory not found: {folder}")
        return 1

    mcp_path = folder / "mcp.json"
    pins_path = folder / "mcp_pins.json"

    try:
        mcp_config = load_mcp_config(mcp_path)
        saved_pins = load_pins(pins_path)
        validate_pin_structure(saved_pins)
        current_pins = pin_tool_schemas(mcp_config)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}")
        return 1

    result = diff_mcp_pins(current_pins, saved_pins)
    if result["matched"]:
        print("OK: MCP tool schemas match saved pins.")
        return 0

    changes = result["changes"]
    print("ALERT: MCP pin mismatch detected!")
    print("  Added   :", changes["added"])
    print("  Modified:", changes["modified"])
    print("  Deleted :", changes["deleted"])
    return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="asg")
    subparsers = parser.add_subparsers(dest="command", required=True)

    verify_p = subparsers.add_parser("verify")
    verify_p.add_argument("--dir", required=True)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "verify":
        return handle_verify(args.dir)

    return 1


if __name__ == "__main__":
    raise SystemExit(main())

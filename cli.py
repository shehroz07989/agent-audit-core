import json
import argparse
import sqlite3
import tempfile
from pathlib import Path

from audit_ledger import (
    PhantomClaimError,
    append_ledger_entry,
    assert_sink_reconciliation,
    create_payload_hash,
    get_connection,
    init_db,
    verify_ledger_chain
)
from mcp_diff import diff_mcp_pins
from mcp_pin import (
    load_mcp_config,
    load_pins,
    pin_tool_schemas,
    save_pins,
    validate_pin_structure,
)


def handle_verify(target_dir: str) -> int:
    """Verify mcp.json tool schemas against saved mcp_pins.json in target_dir.

    Args: target_dir (str) — directory containing mcp.json and mcp_pins.json.
    Returns: int — exit code 0 if all pins match, 1 on error or drift.
    Raises: None (catches OSError and ValueError and returns 1).
    """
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
    except (OSError, ValueError) as exc:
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


def handle_pin(target_dir: str, force: bool = False) -> int:
    """Hash tool schemas in target_dir/mcp.json and save target_dir/mcp_pins.json.

    Args: target_dir (str) — directory with mcp.json; force (bool) — overwrite existing pins.
    Returns: int — exit code 0 on success, 1 on error or existing pins without force.
    Raises: None (catches OSError, ValueError, and TypeError and returns 1).
    """
    folder = Path(target_dir)
    if not folder.is_dir():
        print(f"Error: directory not found: {folder}")
        return 1

    mcp_path = folder / "mcp.json"
    pins_path = folder / "mcp_pins.json"

    if pins_path.exists() and not force:
        print(f"Error: {pins_path} already exists. Use --force to overwrite.")
        return 1

    try:
        mcp_config = load_mcp_config(mcp_path)
        pins = pin_tool_schemas(mcp_config)
        save_pins(pins, pins_path)
    except (OSError, ValueError, TypeError) as exc:
        print(f"Error: {exc}")
        return 1

    print(f"OK: Pinned {len(pins)} tools to {pins_path}.")
    return 0


def handle_reconcile(
    claimed_status: str,
    actual_records: int,
    db_path: str | None = None,
    request_id: str = "cli-reconcile",
) -> int:
    """Reconcile claimed status vs. actual records and optionally log to SQLite ledger.

    Args: claimed_status (str), actual_records (int), db_path (str | None), request_id (str).
    Returns: int — exit code 0 on verified match, 1 on phantom claim, invalid input, or DB error.
    Raises: None (catches ValueError, PhantomClaimError, OSError, and sqlite3.Error).
    """
    try:
        result = assert_sink_reconciliation(claimed_status, actual_records)
    except ValueError as exc:
        print(f"Error: {exc}")
        return 1
    except PhantomClaimError as exc:
        is_phantom = True
        phantom_error = str(exc)
        verdict = "PHANTOM_CLAIM" if claimed_status == "SUCCESS" else "UNEXPECTED_WRITE"
    else:
        is_phantom = False
        verdict = result["verdict"]

    if db_path is not None:
        if not db_path.strip():
            print("Error: db_path cannot be empty")
            return 1 

        payload_hash = create_payload_hash(
            {
                "request_id": request_id,
                "claimed_status": claimed_status,
                "actual_records": actual_records,
            }
        )
        try:
            with get_connection(db_path.strip()) as conn:
                init_db(conn)
                append_ledger_entry(
                    conn,
                    request_id,
                    claimed_status,
                    actual_records,
                    payload_hash,
                    verdict,
                )
        except (OSError, sqlite3.Error, ValueError) as exc:
            print(f"Error: {exc}")
            return 1

    if is_phantom:
        print(f"Error: {phantom_error}")
        return 1

    print(
        f"OK: {verdict} "
        f"(claimed={claimed_status}, actual={actual_records})"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build and configure the argparse CLI parser for the asg command.

    Args: None.
    Returns: argparse.ArgumentParser with verify, pin, reconcile, export-pack, and run-fixtures.
    Raises: None.
    """
    parser = argparse.ArgumentParser(prog="asg")
    subparsers = parser.add_subparsers(dest="command", required=True)

    verify_p = subparsers.add_parser("verify")
    verify_p.add_argument("--dir", required=True)

    pin_p = subparsers.add_parser("pin")
    pin_p.add_argument("--dir", required=True)
    pin_p.add_argument("--force", action="store_true")

    reconcile_p = subparsers.add_parser("reconcile")
    reconcile_p.add_argument("--claimed", required=True)
    reconcile_p.add_argument("--actual", type=int, required=True)
    reconcile_p.add_argument("--db", default=None)
    reconcile_p.add_argument("--request-id", default="cli-reconcile")

    export_p = subparsers.add_parser("export-pack")
    export_p.add_argument("--db", required=True)
    export_p.add_argument("--out", required=True)

    subparsers.add_parser("run-fixtures")

    return parser


def handle_export_pack(db_path: str, out: str) -> int:
    """Verify an audit_ledger SQLite database and export the summary as JSON.

    Args: db_path (str) — existing SQLite ledger file; out (str) — non-existing output JSON path.
    Returns: int — exit code 0 on verified export, 1 on error or tamper detection.
    Raises: None (catches OSError and sqlite3.Error and returns 1).
    """
    clean_db = db_path.strip()
    clean_out = out.strip()

    if not clean_db or not clean_out:
        print("Error: input paths cannot be empty")
        return 1

    input_path = Path(clean_db)
    output_path = Path(clean_out)

    if not input_path.is_file():
        print("Error: database file not found")
        return 1
    if input_path.stat().st_size == 0:
        print("Error: database file is empty")
        return 1
    if not output_path.parent.is_dir():
        print("Error: output folder does not exist")
        return 1
    if output_path.exists():
        print("Error: output file already exists")
        return 1

    try:
        with get_connection(str(input_path)) as conn:
            verified_ledger = verify_ledger_chain(conn)
    except (OSError, sqlite3.Error) as exc:
        print(f"Error: failed to read ledger: {exc}")
        return 1

    if not verified_ledger["valid"]:
        print(f"ALERT: Tamper detected in ledger: {verified_ledger['reason']}")
        return 1

    payload = json.dumps(verified_ledger, indent=2)
    try:
        output_path.write_text(payload, encoding="utf-8")
    except OSError as exc:
        print(f"Error: failed to write export pack: {exc}")
        return 1

    print(f"OK: Exported verified ledger pack to {output_path}")
    return 0


def handle_verify_fixtures(fixture_dir: str = "fixtures") -> int:
    """Run all saved pin, reconcile, and verify fixtures end-to-end.

    Args: fixture_dir (str) — root fixtures directory (default "fixtures").
    Returns: int — exit code 0 if all fixture checks pass, 1 if any check fails.
    Raises: None (catches OSError, ValueError, KeyError, and TypeError per fixture).
    """
    fixture_path = Path(fixture_dir)
    if not fixture_path.is_dir():
        print(f"FAIL: fixture directory not found: {fixture_path}")
        return 1

    all_ok = True

    # 1. pin fixture (isolated in TemporaryDirectory so fixtures/pin/ stays clean)
    try:
        pin_file = fixture_path / "pin" / "mcp.json"
        raw_pin = pin_file.read_text(encoding="utf-8")

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            temp_mcp_file = temp_path / "mcp.json"
            temp_mcp_file.write_text(raw_pin, encoding="utf-8")

            pin_result = handle_pin(str(temp_path))
            if pin_result == 0 and (temp_path / "mcp_pins.json").is_file():
                print("PASS: pin")
            else:
                all_ok = False
                print("FAIL: pin")
    except (OSError, ValueError) as exc:
        all_ok = False
        print(f"FAIL: pin ({exc})")

    # 2. reconcile fixtures (exit code 1 means mismatch was caught)
    reconcile_path = fixture_path / "reconcile"
    if not reconcile_path.is_dir():
        print("FAIL: reconcile directory does not exist in fixtures")
        all_ok = False
    else:
        for filename in ("phantom_db_write.json", "silent_api_drop.json"):
            try:
                reconcile_file = reconcile_path / filename
                loaded_case = json.loads(reconcile_file.read_text(encoding="utf-8"))
                reconcile_result = handle_reconcile(
                    claimed_status=loaded_case["claimed_status"],
                    actual_records=loaded_case["actual_records"],
                    request_id=loaded_case["request_id"],
                )
                # TODO(post-mvp): handle_reconcile currently returns 1 for both ValueError and PhantomClaimError; separate exit codes after MVP.
                if reconcile_result == 1:
                    print(f"PASS: reconcile ({filename})")
                else:
                    print(f"FAIL: reconcile ({filename})")
                    all_ok = False
            except (ValueError, OSError, KeyError, TypeError) as exc:
                print(f"FAIL: reconcile ({filename}): {exc}")
                all_ok = False

    # 3. verify fixture (exit code 1 means tamper was detected)
    verify_path = fixture_path / "verify"
    if not verify_path.is_dir():
        print("FAIL: verify directory does not exist in fixtures")
        all_ok = False
    elif (
        not (verify_path / "mcp.json").is_file()
        or not (verify_path / "mcp_pins.json").is_file()
    ):
        print("FAIL: verify fixture files do not exist")
        all_ok = False
    else:
        verify_result = handle_verify(target_dir=str(verify_path))
        if verify_result == 1:
            print("PASS: verify (tamper detected)")
        else:
            all_ok = False
            print("FAIL: verify (tamper not detected)")

    return 0 if all_ok else 1




def main(argv: list[str] | None = None) -> int:
    """Parse CLI arguments and dispatch to the selected asg subcommand handler.

    Args: argv (list[str] | None) — optional argument list (defaults to sys.argv).
    Returns: int — exit code from the dispatched handler (0 on success, 1 on failure).
    Raises: SystemExit (code 2) if argparse rejects invalid or missing CLI arguments.
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "verify":
        return handle_verify(args.dir)
    if args.command == "pin":
        return handle_pin(args.dir, force=args.force)
    if args.command == "reconcile":
        return handle_reconcile(
            args.claimed,
            args.actual,
            db_path=args.db,
            request_id=args.request_id,
        )
    if args.command == "export-pack":
        return handle_export_pack(args.db, args.out)
    if args.command == "run-fixtures":
        return handle_verify_fixtures()

    return 1


if __name__ == "__main__":
    raise SystemExit(main())

# Architecture & Contract Map

- **audit_ledger.py** — Owns SQLite WAL ledger, SHA-256 hashing, bounded retries, and dual-evidence sink checks.
  - Entry points: `get_connection`, `init_db`, `create_payload_hash`, `append_ledger_entry`, `verify_ledger_chain`, `assert_sink_reconciliation` (raises `PhantomClaimError` on mismatch), `run_with_retry`.
  - Internal helper: `create_row_hash` (used only inside `audit_ledger.py` for prev_hash linking/verification).
- **mcp_pin.py** — Owns reading `mcp.json` / `mcp_pins.json`, validating pin structure, and creating/saving per-tool SHA-256 snapshots.
  - Entry points: `load_mcp_config`, `pin_tool_schemas`, `save_pins`, `load_pins`, `validate_pin_structure`.
- **mcp_diff.py** — Owns comparing current vs. saved tool hashes to detect added, modified, or deleted tools.
  - Entry point: `diff_mcp_pins` -> returns `{"matched": bool, "changes": {"added": [...], "modified": [...], "deleted": [...]}}`.
- **cli.py** — Thin terminal doorway wiring `asg` subcommands (`pin`, `verify`, `reconcile`, `export-pack`, `run-fixtures`) via `build_parser` and `main`.
  - Contract: Prints human-readable status; returns exit code `0` (clean/pass) or `1` (error/drift/tamper/phantom claim).
- **pyproject.toml** — Packaging config mapping the `asg` terminal command to `cli:main`.

# Architecture & Contract Map

- **audit_ledger.py** — Manages the SQLite database, creates hashes, retries failed writes, and checks if agent claims match real database records.
  - Main functions: `get_connection`, `init_db`, `create_payload_hash`, `append_ledger_entry`, `verify_ledger_chain`, `assert_sink_reconciliation` (raises `PhantomClaimError` if records do not match), `run_with_retry`.
  - Helper (internal only): `create_row_hash` (used only inside this file to link and check rows).

- **mcp_pin.py** — Reads `mcp.json` and `mcp_pins.json`, checks that the data format is valid, and saves a hash for each tool.
  - Main functions: `load_mcp_config`, `pin_tool_schemas`, `save_pins`, `load_pins`, `validate_pin_structure`.

- **mcp_diff.py** — Compares current tool hashes with saved hashes to find any added, changed, or deleted tools.
  - Main function: `diff_mcp_pins` -> returns `{"matched": bool, "changes": {"added": [...], "modified": [...], "deleted": [...]}}`.

- **cli.py** — Connects terminal commands (`pin`, `verify`, `reconcile`, `export-pack`, `run-fixtures`) to the files above.
  - Contract: Prints a clear status message and returns `0` if everything is okay, or `1` if there is an error or mismatch.

- **pyproject.toml** — Sets up the `asg` terminal command so it runs `cli:main`.

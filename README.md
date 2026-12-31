# Agent Sink Guard

Catch AI agents that claim `SUCCESS` when `0` records were written (or `FAILED` when records were written), and detect silent MCP tool schema changes ("rug-pulls").

- **Free browser checker (no sign-up, runs in RAM):** https://agent-audit-core.shehrozearshad07.workers.dev/
- **Source repository:** https://github.com/shehroz07989/agent-audit-core

## Install

```bash
pip install agent-sink-guard
```

## Quickstart (CLI)

### 1. Reconcile claim vs. real records (`asg reconcile`)

```bash
# Clean match (exits 0)
asg reconcile --claimed SUCCESS --actual 3

# Phantom claim: claimed SUCCESS, 0 records written (exits 1)
asg reconcile --claimed SUCCESS --actual 0

# Unexpected write: claimed FAILED, 1 record written (exits 1)
asg reconcile --claimed FAILED --actual 1

# Save the result (match or lie) to a local SQLite audit ledger
asg reconcile --claimed SUCCESS --actual 0 --db audit_ledger.db --request-id req-101
```

### 2. Pin and verify MCP tool schemas (`asg pin` & `asg verify`)

`--dir` must point to your own folder containing `mcp.json`. To try it right away, create `./my-mcp-folder/mcp.json` with this minimal example:

```json
{
  "tools": {
    "read_invoice": {
      "type": "object"
    }
  }
}
```

Then pin and verify it:

```bash
# Create SHA-256 hashes of every tool in ./my-mcp-folder/mcp.json -> mcp_pins.json (exits 0)
asg pin --dir ./my-mcp-folder

# Verify current mcp.json against saved mcp_pins.json (exits 0 on match, 1 on added/modified/deleted)
asg verify --dir ./my-mcp-folder
```

### 3. Export a verified ledger summary (`asg export-pack`)

This reads the SQLite `audit_ledger.db` created in Step 1 (not `mcp_pins.json`), verifies its hash chain, and writes `evidence_pack.json`:

```bash
asg export-pack --db audit_ledger.db --out evidence_pack.json
```

## Quickstart (Python SDK)

```python
from audit_ledger import PhantomClaimError, assert_sink_reconciliation

# Clean match
result = assert_sink_reconciliation(claimed_status="SUCCESS", actual_records=2)
print(result)
# {'verdict': 'VERIFIED', 'claimed_status': 'SUCCESS', 'actual_records': 2}

# Phantom claim caught
try:
    assert_sink_reconciliation(claimed_status="SUCCESS", actual_records=0)
except PhantomClaimError as exc:
    print(f"Caught lie: {exc}")
```

## GitHub Action (CI/CD)

Run `asg verify` automatically on every push or Pull Request:

```yaml
steps:
  - uses: actions/checkout@v4
  - uses: shehroz07989/agent-audit-core@main
    with:
      mcp-dir: ./my-mcp-folder
```

## Zero-Payload Privacy

Raw customer prompts and payloads never leave your machine:
- **Local hashing:** `create_payload_hash()` computes a deterministic SHA-256 hex digest locally before saving or syncing.
- **Strict 6-field cloud contract:** `POST /v1/events/ingest` accepts only `request_id`, `payload_hash`, `prev_hash`, `claimed_count`, `actual_count`, and `verdict` — any extra field (such as `prompt`) is rejected with HTTP `400`.
- **100% browser-local web checker:** The hosted diagnostic tool runs entirely in browser RAM using the Web Crypto API (`0` bytes uploaded).

## Full Reference & License

- Architecture overview: [ARCHITECTURE.md](ARCHITECTURE.md)
- Complete CLI, SDK, and cloud contract reference (for AI-assisted Q&A): [llms.txt](llms.txt)
- License: MIT License — see [LICENSE](LICENSE).

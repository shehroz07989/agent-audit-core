import os
import shutil
import time

from audit_ledger import get_connection, init_db, verify_ledger_chain
from exporter import record_and_sync_event

api_key = os.environ["INGEST_API_KEY"]
run_tag = str(int(time.time()))

synced = 0
failed = 0
alerts = 0

with get_connection("phase1_audit.db") as conn:
    init_db(conn)

    for i in range(1, 101):
        request_id = f"p1-{run_tag}-{i}"
        actual = 0 if i % 20 == 0 else 1  # 5 fake lies (20, 40, 60, 80, 100)
        payload = {"step": i, "secret_prompt": "never-uploaded"}

        res = record_and_sync_event(
            conn, request_id, "SUCCESS", actual, payload, api_key
        )

        if res["ingest_status"] == 201:
            synced += 1
        else:
            failed += 1

        if res["alert_body"] and res["alert_body"].get("alert_sent") is True:
            alerts += 1

    clean = verify_ledger_chain(conn)

# Deliberate tamper test on a copy (keeps phase1_audit.db clean)
shutil.copy2("phase1_audit.db", "phase1_audit_tampered.db")
with get_connection("phase1_audit_tampered.db") as tconn:
    tconn.execute("UPDATE audit_ledger SET actual_records = 999 WHERE id = 1;")
    tconn.commit()
    tampered = verify_ledger_chain(tconn)

print("Clean chain valid:", clean["valid"], "| Rows:", clean["checked_rows"])
print("Synced:", synced, "| Failed:", failed, "| Alerts delivered:", alerts)
print("Tamper caught:", tampered["valid"] is False, "|", tampered["reason"])

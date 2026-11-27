import sqlite3


def get_connection(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    return conn


if __name__ == "__main__":
    conn = get_connection("test_ledger.db")
    try:
        mode = conn.execute("PRAGMA journal_mode;").fetchone()
        print("Journal mode:", mode)
    finally:
        conn.close()

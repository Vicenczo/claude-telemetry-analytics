"""
database_setup.py

Reads employees.csv and telemetry_logs.jsonl, then persists both
into a SQLite database (analytics.db).

Dependencies: sqlite3 (stdlib), pandas, json (stdlib)
"""

import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd

# ── Configuration ────────────────────────────────────────────────────────────

CSV_FILE      = Path("employees.csv")
JSONL_FILE    = Path("telemetry_logs.jsonl")
DB_FILE       = Path("analytics.db")

# How many JSONL records to INSERT per transaction (tune for RAM vs speed)
JSONL_CHUNK   = 5_000

# ── Helpers ──────────────────────────────────────────────────────────────────

def table_exists(conn: sqlite3.Connection, table: str) -> bool:
    cur = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
    )
    return cur.fetchone() is not None


def serialize_complex_values(df: pd.DataFrame) -> pd.DataFrame:
    """
    Scan every cell in the DataFrame. Any value that is a list or dict
    is replaced with its JSON string representation so SQLite can store it
    as TEXT.  All other types are left untouched.
    """
    def _serialize(val):
        if isinstance(val, (list, dict)):
            return json.dumps(val, ensure_ascii=False)
        return val

    # applymap was renamed to map in pandas 2.1; support both
    _map = df.map if hasattr(df, "map") and callable(df.map) else df.applymap
    return _map(_serialize)


def create_table_from_df(conn: sqlite3.Connection, df: pd.DataFrame, table: str) -> None:
    """
    Derive a CREATE TABLE statement from a DataFrame and execute it.
    Existing table is dropped first so the schema always matches the file.
    """
    conn.execute(f"DROP TABLE IF EXISTS {table}")

    type_map = {
        "int64":   "INTEGER",
        "float64": "REAL",
        "bool":    "INTEGER",   # SQLite has no BOOLEAN
    }

    col_defs = []
    for col, dtype in df.dtypes.items():
        sql_type = type_map.get(str(dtype), "TEXT")
        col_defs.append(f'    "{col}" {sql_type}')

    ddl = f"CREATE TABLE {table} (\n" + ",\n".join(col_defs) + "\n)"
    conn.execute(ddl)
    conn.commit()


# ── Step 1: employees.csv → table 'employees' ────────────────────────────────

def load_employees(conn: sqlite3.Connection) -> None:
    if not CSV_FILE.exists():
        print(f"[WARN] {CSV_FILE} not found — skipping employees table.")
        return

    print(f"[INFO] Reading {CSV_FILE} …")
    df = pd.read_csv(CSV_FILE)

    # Normalise column names: lowercase, spaces → underscores
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

    print(f"       {len(df):,} rows | columns: {list(df.columns)}")

    df = serialize_complex_values(df)
    create_table_from_df(conn, df, "employees")

    df.to_sql("employees", conn, if_exists="append", index=False)
    conn.commit()

    print(f"[OK]   employees table written ({len(df):,} rows).")


# ── Step 2: telemetry_logs.jsonl → table 'telemetry_logs' ───────────────────

def load_telemetry(conn: sqlite3.Connection) -> None:
    if not JSONL_FILE.exists():
        print(f"[WARN] {JSONL_FILE} not found — skipping telemetry_logs table.")
        return

    print(f"[INFO] Streaming {JSONL_FILE} …")

    table_created = False
    buffer: list[dict] = []
    total_rows = 0

    with JSONL_FILE.open("r", encoding="utf-8") as fh:
        for line_no, raw_line in enumerate(fh, start=1):
            raw_line = raw_line.strip()
            if not raw_line:
                continue  # skip blank lines

            try:
                record = json.loads(raw_line)
            except json.JSONDecodeError as exc:
                print(f"[WARN] Line {line_no}: JSON parse error — {exc}. Skipping.")
                continue

            if not isinstance(record, dict):
                print(f"[WARN] Line {line_no}: expected JSON object, got {type(record).__name__}. Skipping.")
                continue

            buffer.append(record)

            # Flush when buffer reaches chunk size
            if len(buffer) >= JSONL_CHUNK:
                chunk_df = pd.DataFrame(buffer)
                chunk_df.columns = [c.strip().lower().replace(" ", "_") for c in chunk_df.columns]
                chunk_df = serialize_complex_values(chunk_df)

                if not table_created:
                    create_table_from_df(conn, chunk_df, "telemetry_logs")
                    table_created = True

                chunk_df.to_sql("telemetry_logs", conn, if_exists="append", index=False)
                conn.commit()

                total_rows += len(buffer)
                print(f"       … flushed {total_rows:,} rows so far", end="\r", flush=True)
                buffer.clear()

    # Flush remainder
    if buffer:
        chunk_df = pd.DataFrame(buffer)
        chunk_df.columns = [c.strip().lower().replace(" ", "_") for c in chunk_df.columns]
        chunk_df = serialize_complex_values(chunk_df)

        if not table_created:
            create_table_from_df(conn, chunk_df, "telemetry_logs")

        chunk_df.to_sql("telemetry_logs", conn, if_exists="append", index=False)
        conn.commit()
        total_rows += len(buffer)

    print(f"\n[OK]   telemetry_logs table written ({total_rows:,} rows).")


# ── Step 3: Indexes for common query patterns ─────────────────────────────────

def create_indexes(conn: sqlite3.Connection) -> None:
    indexes = [
        # Adjust column names below if your actual schema differs
        ("idx_employees_id",
         "CREATE INDEX IF NOT EXISTS idx_employees_id ON employees(id)"),
        ("idx_telemetry_timestamp",
         "CREATE INDEX IF NOT EXISTS idx_telemetry_timestamp ON telemetry_logs(timestamp)"),
        ("idx_telemetry_employee_id",
         "CREATE INDEX IF NOT EXISTS idx_telemetry_employee_id ON telemetry_logs(employee_id)"),
    ]
    for name, sql in indexes:
        try:
            conn.execute(sql)
            print(f"[OK]   Index '{name}' ensured.")
        except sqlite3.OperationalError as exc:
            # Column may not exist in every schema variant — non-fatal
            print(f"[WARN] Could not create index '{name}': {exc}")
    conn.commit()


# ── Entrypoint ────────────────────────────────────────────────────────────────

def main() -> None:
    print(f"[INFO] Opening database: {DB_FILE}")
    conn = sqlite3.connect(DB_FILE)

    # Write-Ahead Logging → better concurrent read performance
    conn.execute("PRAGMA journal_mode=WAL")
    # Larger page cache speeds up bulk inserts
    conn.execute("PRAGMA cache_size=-64000")   # ~64 MB
    conn.execute("PRAGMA synchronous=NORMAL")

    try:
        load_employees(conn)
        load_telemetry(conn)
        create_indexes(conn)
    except Exception as exc:
        print(f"\n[ERROR] {exc}", file=sys.stderr)
        conn.close()
        sys.exit(1)

    conn.close()
    db_size_mb = DB_FILE.stat().st_size / 1_048_576
    print(f"\n[DONE] {DB_FILE} ready — {db_size_mb:.1f} MB on disk.")


if __name__ == "__main__":
    main()

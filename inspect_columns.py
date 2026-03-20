import sqlite3

DB_PATH = "analytics.db"
TABLES = ["employees", "telemetry_logs"]

with sqlite3.connect(DB_PATH) as conn:
    cursor = conn.cursor()
    for table in TABLES:
        cursor.execute(f"PRAGMA table_info({table})")
        columns = [row[1] for row in cursor.fetchall()]
        print(f"{table}: {columns}")

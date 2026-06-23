"""
database_seeder.py
Generates a SQLite database with ~500 rows of pharmaceutical batch record data,
including deliberately planted data-integrity issues for audit validation testing.
"""

import sqlite3
import random
import os
from datetime import datetime, timedelta


PRODUCT_CODES = ["PROD-001", "PROD-002", "PROD-003", "PROD-004"]
OPERATORS = ["OP-101", "OP-102", "OP-103", "OP-104", "OP-105"]
PARAMETER_NAMES = ["TEMPERATURE", "PH", "PRESSURE", "MIXING_SPEED", "HUMIDITY"]
PARAMETER_UNITS = {
    "TEMPERATURE": "degC",
    "PH": "pH",
    "PRESSURE": "bar",
    "MIXING_SPEED": "rpm",
    "HUMIDITY": "%RH",
}
PARAMETER_RANGES = {
    "TEMPERATURE": (18.0, 25.0),
    "PH": (6.8, 7.4),
    "PRESSURE": (0.9, 1.1),
    "MIXING_SPEED": (45.0, 55.0),
    "HUMIDITY": (40.0, 60.0),
}
AUDIT_ACTIONS = ["BATCH_START", "PARAMETER_RECORD", "DEVIATION_NOTED", "BATCH_COMPLETE", "REVIEW_APPROVED"]


def _ts(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def create_schema(conn: sqlite3.Connection) -> None:
    # Business keys (batch_id, record_id, log_id) are NOT the SQL primary key.
    # This models real-world ETL/CSV import scenarios where duplicates can slip
    # in and must be caught by the rule engine rather than DB constraints.
    conn.executescript("""
        DROP TABLE IF EXISTS audit_logs;
        DROP TABLE IF EXISTS batch_parameters;
        DROP TABLE IF EXISTS batch_records;

        CREATE TABLE batch_records (
            _row_id         INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id        TEXT,
            product_code    TEXT,
            operator_id     TEXT,
            start_timestamp TEXT,
            end_timestamp   TEXT,
            status          TEXT,
            notes           TEXT
        );

        CREATE TABLE batch_parameters (
            _row_id         INTEGER PRIMARY KEY AUTOINCREMENT,
            record_id       TEXT,
            batch_id        TEXT,
            operator_id     TEXT,
            parameter_name  TEXT,
            value           REAL,
            unit            TEXT,
            recorded_at     TEXT,
            status          TEXT
        );

        CREATE TABLE audit_logs (
            _row_id         INTEGER PRIMARY KEY AUTOINCREMENT,
            log_id          TEXT,
            batch_id        TEXT,
            operator_id     TEXT,
            action          TEXT,
            performed_at    TEXT,
            details         TEXT
        );
    """)
    conn.commit()


def seed_batch_records(conn: sqlite3.Connection, n: int = 50) -> list[str]:
    """Seed batch_records; returns list of valid batch_ids."""
    base_date = datetime(2025, 1, 1, 6, 0, 0)
    valid_ids = []
    rows = []

    for i in range(1, n + 1):
        batch_id = f"BATCH-{i:04d}"
        start = base_date + timedelta(days=i - 1, hours=random.randint(0, 4))
        end = start + timedelta(hours=random.randint(4, 12))
        rows.append((
            batch_id,
            random.choice(PRODUCT_CODES),
            random.choice(OPERATORS),
            _ts(start),
            _ts(end),
            random.choice(["COMPLETED", "RELEASED", "IN_PROGRESS"]),
            "Normal batch run"
        ))
        valid_ids.append(batch_id)

    # --- Plant data integrity issues ---

    # Duplicate batch_id (uniqueness violation)
    dup = rows[0]
    rows.append(("BATCH-0001", dup[1], dup[2], dup[3], dup[4], dup[5], "DUPLICATE ENTRY"))

    # Missing required fields (completeness violations)
    rows.append(("BATCH-9001", None, "OP-101", _ts(base_date + timedelta(days=60)), _ts(base_date + timedelta(days=60, hours=8)), "COMPLETED", None))
    rows.append(("BATCH-9002", "PROD-002", None, _ts(base_date + timedelta(days=61)), _ts(base_date + timedelta(days=61, hours=6)), "COMPLETED", None))
    rows.append(("BATCH-9003", "PROD-003", "OP-103", None, _ts(base_date + timedelta(days=62, hours=8)), "COMPLETED", None))

    # Out-of-sequence timestamp (end before start)
    rows.append(("BATCH-9004", "PROD-001", "OP-104",
                 _ts(base_date + timedelta(days=63, hours=10)),
                 _ts(base_date + timedelta(days=63, hours=2)),  # end BEFORE start
                 "COMPLETED", "Timestamp error"))

    # Invalid status value
    rows.append(("BATCH-9005", "PROD-002", "OP-102",
                 _ts(base_date + timedelta(days=64)),
                 _ts(base_date + timedelta(days=64, hours=8)),
                 "UNKNOWN_STATUS", "Bad status"))

    conn.executemany(
        "INSERT INTO batch_records (batch_id,product_code,operator_id,start_timestamp,end_timestamp,status,notes) VALUES (?,?,?,?,?,?,?)", rows
    )
    conn.commit()
    return valid_ids


def seed_batch_parameters(conn: sqlite3.Connection, valid_batch_ids: list[str], n: int = 400) -> None:
    """Seed batch_parameters with normal data plus planted issues."""
    rows = []
    batch_start_map = {}
    for bid, start, end in conn.execute(
        "SELECT batch_id, start_timestamp, end_timestamp FROM batch_records WHERE batch_id NOT LIKE 'BATCH-9%'"
    ):
        batch_start_map[bid] = (
            datetime.fromisoformat(start),
            datetime.fromisoformat(end),
        )

    record_counter = 1
    for _ in range(n):
        bid = random.choice(valid_batch_ids)
        if bid not in batch_start_map:
            continue
        b_start, b_end = batch_start_map[bid]
        param = random.choice(PARAMETER_NAMES)
        lo, hi = PARAMETER_RANGES[param]
        value = round(random.uniform(lo, hi), 3)
        offset = random.uniform(0, (b_end - b_start).total_seconds())
        rec_ts = b_start + timedelta(seconds=offset)
        rows.append((
            f"REC-{record_counter:05d}",
            bid,
            random.choice(OPERATORS),
            param,
            value,
            PARAMETER_UNITS[param],
            _ts(rec_ts),
            "PASS"
        ))
        record_counter += 1

    # --- Plant data integrity issues ---

    # Missing required fields
    rows.append(("REC-99001", valid_batch_ids[0], None, "TEMPERATURE", 22.5, "degC", _ts(datetime(2025, 1, 2, 10, 0)), "PASS"))
    rows.append(("REC-99002", valid_batch_ids[1], "OP-101", None, 7.1, "pH", _ts(datetime(2025, 1, 3, 11, 0)), "PASS"))
    rows.append(("REC-99003", valid_batch_ids[2], "OP-102", "PH", None, "pH", _ts(datetime(2025, 1, 4, 9, 0)), "PASS"))

    # Duplicate record_id
    rows.append(("REC-00001", valid_batch_ids[0], "OP-101", "TEMPERATURE", 23.0, "degC", _ts(datetime(2025, 1, 2, 8, 30)), "PASS"))

    # Orphaned foreign key (batch doesn't exist)
    rows.append(("REC-99010", "BATCH-GHOST-001", "OP-103", "PRESSURE", 1.02, "bar", _ts(datetime(2025, 3, 1, 14, 0)), "PASS"))
    rows.append(("REC-99011", "BATCH-GHOST-002", "OP-104", "HUMIDITY", 50.5, "%RH", _ts(datetime(2025, 3, 2, 15, 0)), "PASS"))

    # Timestamp outside batch window
    rows.append(("REC-99020", valid_batch_ids[0], "OP-101", "TEMPERATURE", 21.0, "degC",
                 _ts(datetime(2024, 6, 1, 12, 0)), "PASS"))  # Way before batch started

    # Statistical outliers (extreme values that pass basic checks but are anomalous)
    rows.append(("REC-99030", valid_batch_ids[3], "OP-105", "TEMPERATURE", 85.7, "degC", _ts(datetime(2025, 2, 10, 9, 0)), "PASS"))
    rows.append(("REC-99031", valid_batch_ids[4], "OP-101", "PH", 1.2, "pH", _ts(datetime(2025, 2, 11, 10, 0)), "PASS"))
    rows.append(("REC-99032", valid_batch_ids[5], "OP-102", "MIXING_SPEED", 310.0, "rpm", _ts(datetime(2025, 2, 12, 11, 0)), "PASS"))
    rows.append(("REC-99033", valid_batch_ids[6], "OP-103", "PRESSURE", 8.9, "bar", _ts(datetime(2025, 2, 13, 12, 0)), "PASS"))

    # Invalid status
    rows.append(("REC-99040", valid_batch_ids[7], "OP-104", "HUMIDITY", 48.0, "%RH", _ts(datetime(2025, 2, 14, 8, 0)), "BAD_STATUS"))

    conn.executemany(
        "INSERT INTO batch_parameters (record_id,batch_id,operator_id,parameter_name,value,unit,recorded_at,status) VALUES (?,?,?,?,?,?,?,?)", rows
    )
    conn.commit()


def seed_audit_logs(conn: sqlite3.Connection, valid_batch_ids: list[str], n: int = 100) -> None:
    """Seed audit_logs with normal entries plus planted issues."""
    rows = []
    for i in range(1, n + 1):
        bid = random.choice(valid_batch_ids)
        ts = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 150), hours=random.randint(6, 20))
        rows.append((
            f"LOG-{i:05d}",
            bid,
            random.choice(OPERATORS),
            random.choice(AUDIT_ACTIONS),
            _ts(ts),
            f"Automated log entry {i}"
        ))

    # Missing required fields
    rows.append(("LOG-99001", valid_batch_ids[0], None, "BATCH_START", _ts(datetime(2025, 1, 5, 8, 0)), "Missing operator"))
    rows.append(("LOG-99002", valid_batch_ids[1], "OP-102", None, _ts(datetime(2025, 1, 6, 9, 0)), "Missing action"))

    # Orphaned foreign key
    rows.append(("LOG-99010", "BATCH-GHOST-003", "OP-101", "BATCH_START", _ts(datetime(2025, 4, 1, 7, 0)), "Orphaned log"))

    # Duplicate log_id
    rows.append(("LOG-00001", valid_batch_ids[2], "OP-103", "REVIEW_APPROVED", _ts(datetime(2025, 1, 10, 16, 0)), "Duplicate log id"))

    conn.executemany(
        "INSERT INTO audit_logs (log_id,batch_id,operator_id,action,performed_at,details) VALUES (?,?,?,?,?,?)", rows
    )
    conn.commit()


def seed_database(db_path: str) -> None:
    os.makedirs(os.path.dirname(db_path), exist_ok=True) if os.path.dirname(db_path) else None
    conn = sqlite3.connect(db_path)
    try:
        create_schema(conn)
        print("  [+] Schema created")
        random.seed(42)
        valid_ids = seed_batch_records(conn, n=50)
        print(f"  [+] batch_records seeded ({conn.execute('SELECT COUNT(*) FROM batch_records').fetchone()[0]} rows)")
        seed_batch_parameters(conn, valid_ids, n=400)
        print(f"  [+] batch_parameters seeded ({conn.execute('SELECT COUNT(*) FROM batch_parameters').fetchone()[0]} rows)")
        seed_audit_logs(conn, valid_ids, n=100)
        print(f"  [+] audit_logs seeded ({conn.execute('SELECT COUNT(*) FROM audit_logs').fetchone()[0]} rows)")
    finally:
        conn.close()


if __name__ == "__main__":
    seed_database("pharma_audit.db")
    print("Database ready: pharma_audit.db")

"""
test_rule_engine.py
Unit tests for the validation rule engine using an in-memory SQLite database.
"""

import os
import sys
import sqlite3
import tempfile
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from rule_engine import RuleEngine


@pytest.fixture
def temp_db():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE batch_records (
            _row_id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id TEXT, product_code TEXT, operator_id TEXT,
            start_timestamp TEXT, end_timestamp TEXT, status TEXT, notes TEXT
        );
        CREATE TABLE batch_parameters (
            _row_id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_id TEXT, batch_id TEXT, operator_id TEXT,
            parameter_name TEXT, value REAL, unit TEXT, recorded_at TEXT, status TEXT
        );
        CREATE TABLE audit_logs (
            _row_id INTEGER PRIMARY KEY AUTOINCREMENT,
            log_id TEXT, batch_id TEXT, operator_id TEXT,
            action TEXT, performed_at TEXT, details TEXT
        );
    """)

    conn.execute("INSERT INTO batch_records (batch_id,product_code,operator_id,start_timestamp,end_timestamp,status,notes) VALUES ('B-001','PROD-1','OP-1','2025-01-01T08:00:00','2025-01-01T16:00:00','COMPLETED',NULL)")
    conn.execute("INSERT INTO batch_records (batch_id,product_code,operator_id,start_timestamp,end_timestamp,status,notes) VALUES ('B-002','PROD-2','OP-2','2025-01-02T08:00:00','2025-01-02T16:00:00','RELEASED',NULL)")
    # Missing product_code
    conn.execute("INSERT INTO batch_records (batch_id,product_code,operator_id,start_timestamp,end_timestamp,status,notes) VALUES ('B-003',NULL,'OP-3','2025-01-03T08:00:00','2025-01-03T16:00:00','COMPLETED',NULL)")
    # Reversed timestamps
    conn.execute("INSERT INTO batch_records (batch_id,product_code,operator_id,start_timestamp,end_timestamp,status,notes) VALUES ('B-004','PROD-1','OP-1','2025-01-04T16:00:00','2025-01-04T08:00:00','COMPLETED',NULL)")

    conn.execute("INSERT INTO batch_parameters (record_id,batch_id,operator_id,parameter_name,value,unit,recorded_at,status) VALUES ('R-001','B-001','OP-1','TEMPERATURE',22.5,'degC','2025-01-01T10:00:00','PASS')")
    # Orphaned FK
    conn.execute("INSERT INTO batch_parameters (record_id,batch_id,operator_id,parameter_name,value,unit,recorded_at,status) VALUES ('R-002','B-GHOST','OP-1','TEMPERATURE',21.0,'degC','2025-01-01T11:00:00','PASS')")
    # Missing operator_id
    conn.execute("INSERT INTO batch_parameters (record_id,batch_id,operator_id,parameter_name,value,unit,recorded_at,status) VALUES ('R-003','B-001',NULL,'PH',7.0,'pH','2025-01-01T12:00:00','PASS')")

    conn.execute("INSERT INTO audit_logs (log_id,batch_id,operator_id,action,performed_at,details) VALUES ('L-001','B-001','OP-1','BATCH_START','2025-01-01T08:01:00','OK')")
    # Orphaned log FK
    conn.execute("INSERT INTO audit_logs (log_id,batch_id,operator_id,action,performed_at,details) VALUES ('L-002','B-MISSING','OP-2','BATCH_COMPLETE','2025-01-02T16:01:00','Orphan')")

    conn.commit()
    conn.close()
    yield path
    os.unlink(path)


@pytest.fixture
def config_path():
    return os.path.join(os.path.dirname(__file__), "..", "config", "validation_rules.yaml")


# --- Completeness ---

def test_completeness_detects_null_product_code(temp_db, config_path):
    engine = RuleEngine(config_path, temp_db)
    import yaml
    with open(config_path) as f:
        config = yaml.safe_load(f)
    rule = next(r for r in config["rules"] if r["id"] == "RULE-001")
    import sqlite3 as _sq
    conn = _sq.connect(temp_db)
    conn.row_factory = _sq.Row
    result = engine._check_completeness(rule, conn)
    conn.close()
    assert result.failed > 0
    affected_records = [f.record_key_value for f in result.findings]
    assert "B-003" in affected_records


# --- Uniqueness ---

def test_uniqueness_passes_with_unique_ids(temp_db, config_path):
    engine = RuleEngine(config_path, temp_db)
    import yaml
    with open(config_path) as f:
        config = yaml.safe_load(f)
    rule = next(r for r in config["rules"] if r["id"] == "RULE-004")
    import sqlite3 as _sq
    conn = _sq.connect(temp_db)
    conn.row_factory = _sq.Row
    result = engine._check_uniqueness(rule, conn)
    conn.close()
    assert result.status == "PASS"


def test_uniqueness_detects_duplicate(temp_db, config_path):
    conn = sqlite3.connect(temp_db)
    # Insert a duplicate record_id — now possible since record_id is not the SQL PK
    conn.execute("INSERT INTO batch_parameters (record_id,batch_id,operator_id,parameter_name,value,unit,recorded_at,status) VALUES ('R-001','B-001','OP-1','TEMPERATURE',23.0,'degC','2025-01-01T10:30:00','PASS')")
    conn.commit()
    conn.close()

    engine = RuleEngine(config_path, temp_db)
    import yaml
    with open(config_path) as f:
        config = yaml.safe_load(f)
    rule = next(r for r in config["rules"] if r["id"] == "RULE-005")
    import sqlite3 as _sq
    conn2 = _sq.connect(temp_db)
    conn2.row_factory = _sq.Row
    result = engine._check_uniqueness(rule, conn2)
    conn2.close()
    assert result.failed >= 2  # both rows with R-001 flagged
    assert any(f.raw_value == "R-001" for f in result.findings)


# --- Referential Integrity ---

def test_referential_integrity_finds_orphaned_parameter(temp_db, config_path):
    engine = RuleEngine(config_path, temp_db)
    import yaml
    with open(config_path) as f:
        config = yaml.safe_load(f)
    rule = next(r for r in config["rules"] if r["id"] == "RULE-007")
    import sqlite3 as _sq
    conn = _sq.connect(temp_db)
    conn.row_factory = _sq.Row
    result = engine._check_referential_integrity(rule, conn)
    conn.close()
    assert result.failed >= 1
    orphaned = [f.raw_value for f in result.findings]
    assert "B-GHOST" in orphaned


def test_referential_integrity_finds_orphaned_log(temp_db, config_path):
    engine = RuleEngine(config_path, temp_db)
    import yaml
    with open(config_path) as f:
        config = yaml.safe_load(f)
    rule = next(r for r in config["rules"] if r["id"] == "RULE-008")
    import sqlite3 as _sq
    conn = _sq.connect(temp_db)
    conn.row_factory = _sq.Row
    result = engine._check_referential_integrity(rule, conn)
    conn.close()
    assert result.failed >= 1
    assert any(f.raw_value == "B-MISSING" for f in result.findings)


# --- Timestamp Sequence ---

def test_timestamp_sequence_catches_reversal(temp_db, config_path):
    engine = RuleEngine(config_path, temp_db)
    import yaml
    with open(config_path) as f:
        config = yaml.safe_load(f)
    rule = next(r for r in config["rules"] if r["id"] == "RULE-009")
    import sqlite3 as _sq
    conn = _sq.connect(temp_db)
    conn.row_factory = _sq.Row
    result = engine._check_timestamp_sequence(rule, conn)
    conn.close()
    assert result.failed >= 1
    assert any(f.record_key_value == "B-004" for f in result.findings)


# --- Value In Set ---

def test_value_in_set_passes_valid_status(temp_db, config_path):
    engine = RuleEngine(config_path, temp_db)
    import yaml
    with open(config_path) as f:
        config = yaml.safe_load(f)
    rule = next(r for r in config["rules"] if r["id"] == "RULE-011")
    import sqlite3 as _sq
    conn = _sq.connect(temp_db)
    conn.row_factory = _sq.Row
    result = engine._check_value_in_set(rule, conn)
    conn.close()
    valid_statuses = {"IN_PROGRESS", "COMPLETED", "FAILED", "QUARANTINED", "RELEASED"}
    for f in result.findings:
        assert f.raw_value not in valid_statuses


# --- Numeric Range ---

def test_numeric_range_detects_out_of_range_ph(temp_db, config_path):
    conn = sqlite3.connect(temp_db)
    conn.execute("INSERT INTO batch_parameters (record_id,batch_id,operator_id,parameter_name,value,unit,recorded_at,status) VALUES ('R-PH-BAD','B-001','OP-1','PH',15.5,'pH','2025-01-01T13:00:00','PASS')")
    conn.commit()
    conn.close()

    engine = RuleEngine(config_path, temp_db)
    import yaml
    with open(config_path) as f:
        config = yaml.safe_load(f)
    rule = next(r for r in config["rules"] if r["id"] == "RULE-014")
    import sqlite3 as _sq
    conn2 = _sq.connect(temp_db)
    conn2.row_factory = _sq.Row
    result = engine._check_numeric_range(rule, conn2)
    conn2.close()
    assert result.failed >= 1
    assert any(f.record_key_value == "R-PH-BAD" for f in result.findings)

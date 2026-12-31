"""Tests for CSV ingestion: column aliases and unreadable numbers."""

import os
import sqlite3
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ingester import ingest_file


def _ingest(tmp_path, csv_text):
    csv_path = tmp_path / "upload.csv"
    csv_path.write_text(csv_text)
    db_path = str(tmp_path / "audit.db")
    return ingest_file(str(csv_path), db_path), db_path


def test_csv_column_aliases_map_to_schema(tmp_path):
    result, db_path = _ingest(
        tmp_path,
        "sample_id,lot,analyst,test,result,units,date\n"
        "R-1,B-1,OP-1,PH,7.1,pH,2025-01-01T10:00:00\n",
    )
    assert result["table"] == "batch_parameters"
    row = sqlite3.connect(db_path).execute(
        "SELECT record_id, batch_id, operator_id, parameter_name, value FROM batch_parameters"
    ).fetchone()
    assert row == ("R-1", "B-1", "OP-1", "PH", 7.1)


def test_unreadable_number_is_stored_as_missing(tmp_path):
    _, db_path = _ingest(
        tmp_path,
        "record_id,batch_id,operator_id,parameter_name,value,unit,recorded_at\n"
        "R-1,B-1,OP-1,PH,not-a-number,pH,2025-01-01T10:00:00\n",
    )
    assert sqlite3.connect(db_path).execute(
        "SELECT value FROM batch_parameters"
    ).fetchone() == (None,)


def test_blank_status_stays_missing(tmp_path):
    _, db_path = _ingest(
        tmp_path,
        "record_id,batch_id,operator_id,parameter_name,value,unit,recorded_at,status\n"
        "R-1,B-1,OP-1,PH,7.1,pH,2025-01-01T10:00:00,\n",
    )
    assert sqlite3.connect(db_path).execute(
        "SELECT status FROM batch_parameters"
    ).fetchone() == (None,)

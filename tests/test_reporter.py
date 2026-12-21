"""The report header must state the result, not claim compliance."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from reporter import generate_reports
from rule_engine import RuleEngine

CONFIG = os.path.join(os.path.dirname(__file__), "..", "config", "validation_rules.yaml")
HEADER = "record_id,batch_id,operator_id,parameter_name,value,unit,recorded_at,status\n"
GOOD = "R-1,B-1,OP-1,PH,7.0,pH,2025-01-01T10:00:00,PASS\n"
BAD = "R-2,B-1,OP-1,PH,15.5,pH,2025-01-01T11:00:00,PASS\n"


@pytest.mark.parametrize("rows, verdict", [
    (GOOD, "No rule violations found"),
    (GOOD + BAD, "1 rule violation found"),
])
def test_header_matches_findings(tmp_path, rows, verdict):
    from ingester import ingest_file

    csv_path, db_path = tmp_path / "data.csv", str(tmp_path / "audit.db")
    csv_path.write_text(HEADER + rows)
    ingest_file(str(csv_path), db_path)
    _, html_path = generate_reports(
        RuleEngine(CONFIG, db_path).run_all(), [], dataset_name="data.csv", output_dir=str(tmp_path)
    )
    with open(html_path) as f:
        html = f.read()
    assert f'<span class="tag">{verdict}</span>' in html
    assert "Compliant" not in html

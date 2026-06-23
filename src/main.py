"""
main.py
Orchestrates the full 21 CFR Part 11 data integrity audit pipeline:
  1. Seed the database (if not present)
  2. Run the rule-based validation engine
  3. Run ML anomaly detection
  4. Generate CSV + HTML reports
"""

import os
import sys
import yaml

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "src"))

from database_seeder import seed_database
from rule_engine import RuleEngine
from anomaly_detector import AnomalyDetector
from reporter import generate_reports

DB_PATH = os.path.join(PROJECT_ROOT, "pharma_audit.db")
CONFIG_PATH = os.path.join(PROJECT_ROOT, "config", "validation_rules.yaml")
REPORTS_DIR = os.path.join(PROJECT_ROOT, "reports")


def print_section(title: str) -> None:
    width = 60
    print(f"\n{'=' * width}")
    print(f"  {title}")
    print(f"{'=' * width}")


def main() -> None:
    print_section("STEP 1: Database Seeding")
    if os.path.exists(DB_PATH):
        print(f"  [i] Database already exists at {DB_PATH} — skipping seed.")
        print("      (Delete pharma_audit.db and re-run to regenerate.)")
    else:
        print(f"  [+] Seeding database at {DB_PATH}")
        seed_database(DB_PATH)

    print_section("STEP 2: Loading Config")
    with open(CONFIG_PATH) as f:
        config = yaml.safe_load(f)
    print(f"  [+] Loaded {len(config.get('rules', []))} validation rules")
    print(f"  [+] Dataset: {config.get('dataset_name')}")

    print_section("STEP 3: Rule-Based Validation")
    engine = RuleEngine(CONFIG_PATH, DB_PATH)
    rule_results = engine.run_all()

    total_findings = sum(r.failed for r in rule_results)
    critical = sum(1 for r in rule_results for f in r.findings if f.severity == "critical")
    major = sum(1 for r in rule_results for f in r.findings if f.severity == "major")
    minor = sum(1 for r in rule_results for f in r.findings if f.severity == "minor")
    print(f"\n  Summary: {total_findings} total findings — {critical} critical / {major} major / {minor} minor")

    print_section("STEP 4: ML Anomaly Detection (Isolation Forest)")
    detector = AnomalyDetector(config, DB_PATH)
    anomaly_findings = detector.detect()
    print(f"  [+] Anomalies detected: {len(anomaly_findings)}")
    if anomaly_findings:
        print(f"  Top anomalies by score:")
        for a in anomaly_findings[:5]:
            print(f"    {a.record_id} | {a.parameter_name} = {a.value} {a.unit} | score={a.anomaly_score:.4f}")

    print_section("STEP 5: Report Generation")
    csv_path, html_path = generate_reports(
        rule_results,
        anomaly_findings,
        dataset_name=config.get("dataset_name", "Unknown"),
        output_dir=REPORTS_DIR,
    )
    print(f"  [+] CSV report: {csv_path}")
    print(f"  [+] HTML report: {html_path}")

    print_section("AUDIT COMPLETE")
    print(f"  Dataset     : {config.get('dataset_name')}")
    print(f"  Rules run   : {len(rule_results)}")
    print(f"  Findings    : {total_findings} ({critical} critical, {major} major, {minor} minor)")
    print(f"  ML anomalies: {len(anomaly_findings)}")
    print(f"  Reports     : {REPORTS_DIR}/")
    print()


if __name__ == "__main__":
    main()

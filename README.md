# PharmAudit — 21 CFR Part 11 Data Integrity Toolkit

A modular, config-driven Python toolkit for auditing pharmaceutical batch records and electronic logs against **21 CFR Part 11** data integrity expectations, including ALCOA+ principles and ML-powered anomaly detection.

---

## Architecture

```
pharma-data-integrity-audit/
├── config/
│   └── validation_rules.yaml   # All rules defined here — no code changes needed
├── src/
│   ├── database_seeder.py      # Generates SQLite DB with 500+ rows + planted issues
│   ├── rule_engine.py          # Config-driven validation engine
│   ├── anomaly_detector.py     # Isolation Forest ML anomaly detection
│   ├── reporter.py             # CSV + HTML report generation
│   └── main.py                 # Pipeline orchestrator
├── tests/
│   └── test_rule_engine.py     # Pytest unit tests for each check type
├── reports/                    # Auto-generated output (gitignored)
├── requirements.txt
└── README.md
```

### Data Flow

```
SQLite DB (pharma_audit.db)
        │
        ▼
┌─────────────────────┐     ┌──────────────────────────┐
│   Rule Engine       │     │   Anomaly Detector       │
│  (YAML-driven)      │     │  (Isolation Forest)      │
│  ─ completeness     │     │  ─ Per-parameter groups  │
│  ─ uniqueness       │     │  ─ contamination=5%      │
│  ─ ref. integrity   │     └──────────────────────────┘
│  ─ timestamp seq.   │              │
│  ─ value_in_set     │              │
│  ─ numeric_range    │              │
└─────────────────────┘              │
        │                            │
        └─────────┬──────────────────┘
                  ▼
         ┌──────────────┐
         │   Reporter   │
         │  CSV + HTML  │
         └──────────────┘
```

---

## ALCOA+ Mapping

| ALCOA+ Principle | Rule(s) Enforcing It |
|---|---|
| **Attributable** | RULE-001, RULE-002, RULE-007, RULE-008 — ensures operator_id and batch linkage are present and valid |
| **Legible** | Value-in-set checks (RULE-011, RULE-012) — enforces controlled vocabulary |
| **Contemporaneous** | RULE-003, RULE-009, RULE-010 — validates timestamps exist and are in logical sequence |
| **Original** | RULE-004, RULE-005, RULE-006 — no duplicate primary keys |
| **Accurate** | RULE-013, RULE-014 — numeric range checks on measured parameters |
| **Complete** | RULE-001 through RULE-003 — no required fields are null |
| **Consistent** | Referential integrity rules — cross-table consistency |
| **Enduring** | Database-backed immutable audit trail |
| **Available** | Reports auto-generated at each audit run |

---

## Setup

```bash
# 1. Clone
git clone https://github.com/akashscherian/pharma-data-integrity-audit.git
cd pharma-data-integrity-audit

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the full audit pipeline
python src/main.py
```

Reports are written to `reports/` as:
- `audit_exceptions_<timestamp>.csv`
- `audit_report_<timestamp>.html`

Open the HTML file in any browser to view the interactive audit dashboard.

---

## Adding a New Rule (YAML Only)

No code changes are required to add new validation rules. Simply append to `config/validation_rules.yaml`:

```yaml
- id: RULE-015
  name: value_range_check_humidity
  description: "Humidity must be between 20% and 90% RH"
  table: batch_parameters
  check_type: numeric_range
  field: value
  filter_field: parameter_name
  filter_value: "HUMIDITY"
  min_value: 20.0
  max_value: 90.0
  severity: minor
  alcoa_principle: accurate
```

**Supported `check_type` values:**

| check_type | Description |
|---|---|
| `completeness` | No nulls in specified `fields` list |
| `uniqueness` | No duplicate values in specified `field` |
| `referential_integrity` | All FK values exist in parent table |
| `timestamp_sequence` | `end_field` > `start_field` |
| `timestamp_within_batch` | Recording timestamp falls within batch window |
| `value_in_set` | Field value must be in `allowed_values` list |
| `numeric_range` | Numeric field within `[min_value, max_value]` |

---

## Running Tests

```bash
pytest tests/ -v
```

---

## Sample Output

### Console

```
============================================================
  STEP 3: Rule-Based Validation
============================================================
  [✓] RULE-001 completeness_batch_records → PASS (0 findings)
  [✗] RULE-002 completeness_batch_parameters → FAIL (3 findings)
  [✗] RULE-004 uniqueness_batch_id → FAIL (2 findings)
  [✗] RULE-007 referential_integrity_parameters_to_batches → FAIL (2 findings)
  [✗] RULE-009 timestamp_sequence_batch → FAIL (1 findings)
  ...

  Summary: 24 total findings — 12 critical / 9 major / 3 minor

============================================================
  STEP 4: ML Anomaly Detection (Isolation Forest)
============================================================
  [+] Anomalies detected: 21
  Top anomalies by score:
    REC-99030 | TEMPERATURE = 85.7 degC | score=-0.2341
    REC-99031 | PH = 1.2 pH | score=-0.1987
    REC-99032 | MIXING_SPEED = 310.0 rpm | score=-0.1854
```

### HTML Report

The HTML report includes:
- **Summary dashboard** with metric cards (total records, pass/fail, severity counts)
- **Rule execution table** showing every rule's outcome with colour-coded status
- **Findings table** sorted by severity with ALCOA+ principle tags
- **ML anomaly table** with Isolation Forest anomaly scores

---

## Planted Data Integrity Issues

The seeder deliberately injects these issues for demonstration:

| Category | Count | Examples |
|---|---|---|
| Missing required fields | ~8 | NULL operator_id, NULL product_code |
| Duplicate primary keys | 3 | BATCH-0001, REC-00001, LOG-00001 |
| Orphaned foreign keys | 4 | BATCH-GHOST-001/002, BATCH-GHOST-003 |
| Out-of-sequence timestamps | 2 | end before start, recording outside batch window |
| Invalid status values | 2 | UNKNOWN_STATUS, BAD_STATUS |
| Statistical outliers | 4 | Temperature 85.7°C, pH 1.2, RPM 310, Pressure 8.9 |

---

## Tech Stack

- **Python 3.11+** — core language
- **SQLite** — embedded relational database (no server required)
- **PyYAML** — config-driven rule definitions
- **pandas** — data loading for ML pipeline
- **scikit-learn** — Isolation Forest anomaly detection
- **NumPy** — numerical operations

---

*This toolkit is designed for demonstration and educational purposes. In a regulated GxP environment, additional validation (IQ/OQ/PQ), 21 CFR Part 11 electronic signature controls, and audit trail immutability guarantees would be required.*

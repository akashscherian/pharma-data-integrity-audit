# PharmAudit — 21 CFR Part 11 Data Integrity Toolkit

[![tests](https://github.com/akashscherian/pharma-data-integrity-audit/actions/workflows/tests.yml/badge.svg)](https://github.com/akashscherian/pharma-data-integrity-audit/actions/workflows/tests.yml)

A full-stack pharmaceutical data integrity audit platform that checks batch records for data integrity problems, using rules based on **21 CFR Part 11** and **ALCOA+** principles. Supports structured data files (CSV, Excel), scanned paper records (PDF), and photos of handwritten forms — with AI-powered extraction via **Anthropic Claude** or **OpenAI GPT-4o**.

---

![PharmAudit report for the sample dataset](docs/report.png)

## What It Does

Pharmaceutical batch records must meet strict data integrity standards under FDA 21 CFR Part 11. PharmAudit automates the entire audit process:

1. **Ingests** batch data from any format — upload a CSV, Excel, PDF, or even a photo of a paper record
2. **Extracts** structured data from PDFs and images using Claude Vision or GPT-4o
3. **Validates** every record against 14 configurable compliance rules (completeness, uniqueness, referential integrity, timestamp sequencing, value control, numeric ranges)
4. **Detects** statistical anomalies using Isolation Forest ML — catches out-of-spec readings that pass rule checks
5. **Reports** a rich dark-themed HTML audit report with expandable findings, plain-English explanations, correction guidance, and a data quality score

---

## Key Features

### AI-Powered Document Extraction
- Upload PDFs of printed batch records or photos of handwritten forms
- Claude (Anthropic) or GPT-4o (OpenAI) extracts structured tabular data automatically
- PDFs are automatically converted to images when using OpenAI
- Extracted data is validated through the same compliance pipeline as structured files

### Config-Driven Rule Engine
- All 14 validation rules defined in a single YAML file — no code changes needed to add or modify rules
- 7 check types: `completeness`, `uniqueness`, `referential_integrity`, `timestamp_sequence`, `timestamp_within_batch`, `value_in_set`, `numeric_range`
- Every finding includes a plain-English description of what the violation means and step-by-step correction guidance

### ML Anomaly Detection
- Isolation Forest algorithm detects statistical outliers per parameter group
- Catches readings that are within spec limits but abnormal relative to the overall data distribution
- Each anomaly flagged with an anomaly score and investigation guidance

### Smart Auto-Repair
- When only measurement data is uploaded (no batch header records), PharmAudit automatically infers batch record stubs from the parameter data — avoiding hundreds of "orphaned foreign key" findings (see [Known Limitations](#known-limitations))

### Dark-Themed Audit Report
- Interactive HTML report with expandable rows — click any finding to see a two-panel explanation: what it means and how to fix it
- Data quality score with animated progress bar
- Passed checks section with green cards for every rule that found zero issues
- Findings sorted by severity (Critical → Major → Minor)
- ALCOA+ principle tags on every finding

---

## Architecture

```
pharma-data-integrity-audit/
├── config/
│   └── validation_rules.yaml     # All 14 rules defined here
├── src/
│   ├── app.py                    # Flask web server (port 5001)
│   ├── ingester.py               # Multi-format ingestion + AI extraction
│   ├── rule_engine.py            # YAML-driven compliance validator
│   ├── anomaly_detector.py       # Isolation Forest ML detection
│   ├── reporter.py               # Dark-theme HTML + CSV report generator
│   ├── database_seeder.py        # Demo DB with 500+ rows + planted violations
│   └── main.py                   # CLI pipeline orchestrator
├── templates/
│   └── index.html                # Dark-theme upload UI
├── tests/
│   ├── sample_excels/            # 4 Excel test files (clean + violations)
│   ├── sample_pdfs/              # 3 PDF batch records (clean, violations, audit log)
│   ├── sample_images/            # 2 images (handwritten form, QC results sheet)
│   ├── generate_test_files.py    # Script that generates all test files
│   ├── test_ingester.py          # Pytest: file ingestion
│   ├── test_reporter.py          # Pytest: report badge
│   └── test_rule_engine.py       # Pytest: rule engine
├── reports/                      # Auto-generated reports (gitignored)
├── requirements.txt
└── run.sh                        # Launcher for macOS and Linux
```

### Data Flow

```
Upload (CSV / Excel / PDF / Image)
         │
         ▼
  ┌──────────────────────────────────────┐
  │            ingester.py               │
  │  CSV/Excel → pandas → SQLite         │
  │  PDF/Image → Claude or GPT-4o        │
  │              → JSON → SQLite         │
  │  Auto-generate batch stubs if needed │
  └──────────────────────────────────────┘
         │
         ▼
  ┌──────────────────┐   ┌──────────────────────────┐
  │  rule_engine.py  │   │   anomaly_detector.py    │
  │  14 YAML rules   │   │   Isolation Forest ML    │
  │  ALCOA+ mapped   │   │   Per-parameter groups   │
  └──────────────────┘   └──────────────────────────┘
         │                         │
         └──────────┬──────────────┘
                    ▼
           ┌─────────────┐
           │ reporter.py │
           │ HTML + CSV  │
           └─────────────┘
```

---

## ALCOA+ Mapping

| ALCOA+ Principle | Rules |
|---|---|
| **Attributable** | RULE-001, RULE-002, RULE-007, RULE-008: required fields are filled and records link to a real batch |
| **Contemporaneous** | RULE-003, RULE-009, RULE-010: timestamps exist and are in a logical order |
| **Original** | RULE-004, RULE-005, RULE-006: no duplicate identifiers |
| **Accurate** | RULE-011 to RULE-014: allowed status values and plausible measurements |

Legible, Complete, Consistent, Enduring and Available do not have a dedicated rule yet.

---

## Quick Start (macOS / Linux)

```bash
git clone https://github.com/akashscherian/pharma-data-integrity-audit.git
cd pharma-data-integrity-audit
bash run.sh
```

`run.sh` automatically:
- Creates a virtual environment on first run
- Installs all dependencies
- Starts the Flask server
- Opens **http://localhost:5001** in your browser

To stop: press `Ctrl+C` in the terminal.

---

## Manual Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Web UI
python src/app.py

# CLI pipeline (uses seeded demo database)
python src/main.py
```

---

## Supported File Formats

| Format | How It's Processed | API Key Required |
|---|---|---|
| `.csv` | Direct pandas parsing | No |
| `.xlsx` / `.xls` | Multi-sheet Excel — each sheet mapped to a table | No |
| `.pdf` | AI vision extraction (Claude native PDF / GPT-4o via page images) | Yes |
| `.png` / `.jpg` / `.jpeg` / `.webp` | AI vision extraction | Yes |

---

## Validation Rules

| Rule ID | Name | Check Type | Severity |
|---|---|---|---|
| RULE-001 | completeness_batch_records | completeness | critical |
| RULE-002 | completeness_batch_parameters | completeness | critical |
| RULE-003 | completeness_audit_logs | completeness | critical |
| RULE-004 | uniqueness_batch_id | uniqueness | critical |
| RULE-005 | uniqueness_record_id | uniqueness | critical |
| RULE-006 | uniqueness_log_id | uniqueness | critical |
| RULE-007 | referential_integrity_parameters_to_batches | referential_integrity | critical |
| RULE-008 | referential_integrity_logs_to_batches | referential_integrity | major |
| RULE-009 | timestamp_sequence_batch | timestamp_sequence | critical |
| RULE-010 | timestamp_sequence_parameters_within_batch | timestamp_within_batch | major |
| RULE-011 | status_value_check_batch | value_in_set | major |
| RULE-012 | status_value_check_parameters | value_in_set | major |
| RULE-013 | value_range_check_temperature | numeric_range | major |
| RULE-014 | value_range_check_ph | numeric_range | minor |

---

## Adding a New Rule (No Code Required)

Append to `config/validation_rules.yaml`:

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

---

## Test Files

Run to generate all sample files:

```bash
python tests/generate_test_files.py
```

| File | Purpose | Planted Issues |
|---|---|---|
| `sample_excels/1_batch_parameters_single_sheet.xlsx` | Basic CSV-style upload | None |
| `sample_excels/2_multi_sheet_all_tables.xlsx` | Multi-table Excel | None |
| `sample_excels/3_flexible_column_names.xlsx` | Non-standard column names | None |
| `sample_excels/4_large_realistic_dataset.xlsx` | 197 rows, realistic dataset | 7 planted violations |
| `sample_pdfs/1_clean_batch_record.pdf` | Printed batch record | None |
| `sample_pdfs/2_multi_batch_with_violations.pdf` | Two-batch record | Duplicate ID, missing value, out-of-range temp |
| `sample_pdfs/3_audit_log_report.pdf` | Audit trail only | None |
| `sample_images/1_handwritten_batch_record.png` | Simulated handwritten form | Missing moisture value |
| `sample_images/2_qc_results_sheet.jpg` | QC lab results sheet | None |

---

## Tech Stack

| Layer | Technology |
|---|---|
| Web Framework | Flask 3.x |
| AI Extraction | Anthropic Claude (claude-sonnet-4-6), OpenAI GPT-4o |
| PDF Rendering | PyMuPDF (fitz) |
| Data Processing | pandas, NumPy |
| ML Anomaly Detection | scikit-learn (Isolation Forest) |
| Database | SQLite (embedded, no server) |
| Config | PyYAML |
| Excel | openpyxl |
| Frontend | Vanilla HTML/CSS/JS, dark theme |

---

## Known Limitations

- **Inferred batch records.** If a file has measurements but no batch headers, PharmAudit creates placeholder headers so the other rules can run. Rules that check batch headers then pass on data the tool made up. A real audit should report the headers as missing.
- **Missing status defaults to PASS.** A measurement without a status is stored as `PASS` instead of being flagged.
- **Rules with nothing to check show PASS.** For example, the audit log rules pass when no audit log was uploaded.

---

## Running Tests

```bash
pytest tests/ -v
```

---

*Designed for demonstration and portfolio purposes. In a regulated GxP environment, additional validation (IQ/OQ/PQ), electronic signature controls, and audit trail immutability guarantees would be required per 21 CFR Part 11.*

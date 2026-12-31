# PharmAudit

[![tests](https://github.com/akashscherian/pharma-data-integrity-audit/actions/workflows/tests.yml/badge.svg)](https://github.com/akashscherian/pharma-data-integrity-audit/actions/workflows/tests.yml)

PharmAudit is a web app that checks pharmaceutical batch records for bad data, such as missing fields, duplicate IDs and impossible timestamps, and explains every problem in a report.

**[Try it in the browser](https://akashscherian.github.io/akash-portfolio/#pharmaudit)** (a small JavaScript version of the 14 rules, with made-up data)

![PharmAudit report for a sample dataset, showing totals and the result of each rule](docs/report.png)

This is a demo, built with AI coding tools. Its rules are based on 21 CFR Part 11, the US regulation for electronic records, and on the ALCOA+ data integrity principles. Passing them doesn't prove that a record or a system meets the regulation.

## Run it

You need Python 3. On macOS or Linux:

```bash
git clone https://github.com/akashscherian/pharma-data-integrity-audit.git
cd pharma-data-integrity-audit
bash run.sh
```

The first run installs the dependencies, then opens http://localhost:5001. Upload `tests/sample_excels/2_multi_sheet_all_tables.xlsx` and you should get 12 findings.

On Windows, create a virtual environment, run `pip install -r requirements.txt` and then `python src/app.py`.

To run it without the web page, on a generated database with planted errors:

```bash
venv/bin/python src/main.py
```

The HTML and CSV reports are saved in `reports/`.

## How it works

1. **Read the file.** CSV and Excel (`.xlsx`) files are read with pandas, and common column names are matched automatically. PDFs and photos are sent to Claude or GPT-4o, which returns the data as JSON. That part needs your own API key.
2. **Check the rules.** The data goes into a temporary SQLite database and 14 rules run on it.
3. **Look for outliers.** An Isolation Forest (scikit-learn) flags unusual measurements that the rules let through.
4. **Write the report.** Each finding says what is wrong, why it matters and how to fix it.

| Rules | What they check |
|---|---|
| 001 to 003 | Required fields are filled |
| 004 to 006 | IDs are unique |
| 007, 008 | Measurements and log entries belong to a real batch |
| 009, 010 | Times are in a possible order |
| 011, 012 | Status values are on the allowed list |
| 013, 014 | Temperature and pH are physically plausible |

The rules live in [`config/validation_rules.yaml`](config/validation_rules.yaml). A new rule of an existing type needs only a YAML entry, no code.

## Test it

```bash
venv/bin/pip install pytest
venv/bin/python -m pytest tests/
```

The tests cover the rule engine, CSV reading and the report header. They don't cover the AI extraction.

## Limits

- If a file has measurements but no batch headers, PharmAudit creates placeholder headers, and the header rules then pass on data it made up. A real audit should report them as missing.
- A rule with nothing to check shows `PASS`.
- The outlier check is set to flag about 5% of the readings for each parameter, so some of what it flags is normal.
- Old `.xls` files don't work. Save them as `.xlsx` first.

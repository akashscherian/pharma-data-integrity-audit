"""
rule_engine.py
Config-driven validation engine for 21 CFR Part 11 data-integrity checks.
Reads rules from YAML and returns per-record pass/fail results with severity.
"""

import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import yaml


SEVERITY_ORDER = {"critical": 3, "major": 2, "minor": 1}


@dataclass
class Finding:
    rule_id: str
    rule_name: str
    table: str
    record_key: str
    record_key_value: Any
    field_name: str
    issue: str
    severity: str
    alcoa_principle: str
    raw_value: Any = None
    description: str = ""
    how_to_fix: str = ""

    def to_dict(self) -> dict:
        return {
            "rule_id": self.rule_id,
            "rule_name": self.rule_name,
            "table": self.table,
            "record_key_value": self.record_key_value,
            "field_name": self.field_name,
            "issue": self.issue,
            "severity": self.severity,
            "alcoa_principle": self.alcoa_principle,
            "raw_value": self.raw_value,
            "description": self.description,
            "how_to_fix": self.how_to_fix,
        }


@dataclass
class RuleResult:
    rule_id: str
    rule_name: str
    table: str
    check_type: str
    severity: str
    total_checked: int = 0
    findings: list[Finding] = field(default_factory=list)

    @property
    def passed(self) -> int:
        return self.total_checked - len(self.findings)

    @property
    def failed(self) -> int:
        return len(self.findings)

    @property
    def status(self) -> str:
        return "PASS" if not self.findings else "FAIL"


# ── Description helpers ───────────────────────────────────────────────────────

def _desc_completeness(fld: str) -> tuple[str, str]:
    return (
        f"The required field '{fld}' contains no value (NULL or empty). "
        f"Under 21 CFR Part 11 and ALCOA+ (Attributable / Complete), every mandatory field must be populated "
        f"so that the record can be traced to a responsible person and verified as complete.",
        f"Locate the original source document (batch record, lab logbook, or instrument printout) and "
        f"enter the correct value for '{fld}'. If the data was never captured, open a deviation report "
        f"documenting the data gap and perform a risk assessment."
    )


def _desc_uniqueness(fld: str, val: Any) -> tuple[str, str]:
    return (
        f"Duplicate value '{val}' found in '{fld}'. Every record must have a unique identifier to prevent "
        f"ambiguity. Duplicates violate the ALCOA+ principle of 'Original' — data must be the first-captured, "
        f"unaltered version.",
        f"Review all records sharing this value. Identify the original entry, determine how the duplicate "
        f"was created (re-import, manual error, system issue), and either delete the extra copy or assign a "
        f"correct unique identifier. Document the full investigation in the audit trail."
    )


def _desc_referential_integrity(fk: str, val: Any, ref_table: str, ref_field: str) -> tuple[str, str]:
    return (
        f"The value '{val}' in '{fk}' references a record in '{ref_table}.{ref_field}' that does not exist. "
        f"This is an 'orphaned' record — it has no valid parent and cannot be traced to a verified batch, "
        f"violating ALCOA+ Attributable.",
        f"Options: (1) Create the missing parent record in '{ref_table}' if the batch genuinely existed, "
        f"(2) Correct the '{fk}' value to match an existing valid ID, or (3) Delete the orphaned record "
        f"if it was entered in error. All changes must be documented with who, when, and why."
    )


def _desc_timestamp_sequence(start_f: str, end_f: str, start_val: str, end_val: str) -> tuple[str, str]:
    return (
        f"The end timestamp ({end_val}) is not after the start timestamp ({start_val}). "
        f"This is chronologically impossible and violates ALCOA+ Contemporaneous — records must reflect "
        f"the true sequence of events.",
        f"Verify the correct start and end times from the original source documents (batch manufacturing "
        f"record, equipment logs). Correct the timestamps with documented justification. Also investigate "
        f"whether a system clock error, time-zone mismatch, or manual entry mistake caused this."
    )


def _desc_timestamp_within_batch(ts_field: str, rec_ts: str, b_start: str, b_end: str) -> tuple[str, str]:
    return (
        f"The recorded timestamp ({rec_ts}) falls outside the active batch window "
        f"[{b_start} → {b_end}]. Parameter readings must be captured during the batch's active period. "
        f"This may mean the reading was linked to the wrong batch, or the timestamp was entered incorrectly.",
        f"Confirm the correct batch ID and timestamp from the instrument printout or paper logbook. "
        f"If the batch window itself is wrong, correct it with justification. If the measurement belongs "
        f"to a different batch, re-assign it and document the change with a reason."
    )


def _desc_value_in_set(fld: str, val: Any, allowed: set) -> tuple[str, str]:
    return (
        f"The value '{val}' in '{fld}' is not in the list of approved values. Controlled vocabulary "
        f"enforces data consistency and enables reliable filtering and reporting — unrecognised values "
        f"undermine data integrity and can break downstream systems.",
        f"Correct the value to one of the permitted options: {sorted(allowed)}. "
        f"If a new value is legitimately required by your process, initiate a change control procedure "
        f"to formally add it to the approved list before using it."
    )


def _desc_numeric_range(fld: str, val: Any, min_val: Any, max_val: Any, filter_val: str | None) -> tuple[str, str]:
    param = filter_val or fld
    return (
        f"The measured value {val} for '{param}' is outside the acceptable range [{min_val} – {max_val}]. "
        f"Out-of-range values may indicate an instrument error, calibration drift, transcription mistake, "
        f"or a genuine process deviation — all of which require investigation.",
        f"Step 1: Verify the reading against the original instrument printout or raw data file. "
        f"Step 2: Check the instrument's calibration status and last qualification date. "
        f"Step 3: If confirmed out of range, initiate an OOS (Out-of-Specification) investigation per "
        f"your SOP and document all findings with supporting evidence."
    )


# ── RuleEngine ────────────────────────────────────────────────────────────────

class RuleEngine:
    def __init__(self, config_path: str, db_path: str):
        with open(config_path) as f:
            self.config = yaml.safe_load(f)
        self.db_path = db_path
        self.dataset_name = self.config.get("dataset_name", "Unknown")

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _pk_for_table(self, table: str) -> str:
        pk_map = {
            "batch_records":    "batch_id",
            "batch_parameters": "record_id",
            "audit_logs":       "log_id",
        }
        return pk_map.get(table, "rowid")

    # ------------------------------------------------------------------
    # Individual check implementations
    # ------------------------------------------------------------------

    def _check_completeness(self, rule: dict, conn: sqlite3.Connection) -> RuleResult:
        result = RuleResult(rule["id"], rule["name"], rule["table"], "completeness", rule["severity"])
        pk = self._pk_for_table(rule["table"])
        rows = conn.execute(f"SELECT * FROM {rule['table']}").fetchall()
        result.total_checked = len(rows) * len(rule["fields"])
        for row in rows:
            for fld in rule["fields"]:
                val = row[fld] if fld in row.keys() else None
                if val is None or (isinstance(val, str) and val.strip() == ""):
                    desc, fix = _desc_completeness(fld)
                    result.findings.append(Finding(
                        rule_id=rule["id"], rule_name=rule["name"], table=rule["table"],
                        record_key=pk, record_key_value=row[pk], field_name=fld,
                        issue=f"Required field '{fld}' is NULL or empty",
                        severity=rule["severity"], alcoa_principle=rule.get("alcoa_principle", ""),
                        raw_value=val, description=desc, how_to_fix=fix,
                    ))
        return result

    def _check_uniqueness(self, rule: dict, conn: sqlite3.Connection) -> RuleResult:
        result = RuleResult(rule["id"], rule["name"], rule["table"], "uniqueness", rule["severity"])
        fld = rule["field"]
        pk = self._pk_for_table(rule["table"])
        duplicates = conn.execute(f"""
            SELECT {fld}, COUNT(*) as cnt FROM {rule['table']}
            GROUP BY {fld} HAVING COUNT(*) > 1
        """).fetchall()
        all_rows = conn.execute(f"SELECT {pk}, {fld} FROM {rule['table']}").fetchall()
        result.total_checked = len(all_rows)
        dup_vals = {row[fld] for row in duplicates}
        for row in all_rows:
            if row[fld] in dup_vals:
                desc, fix = _desc_uniqueness(fld, row[fld])
                result.findings.append(Finding(
                    rule_id=rule["id"], rule_name=rule["name"], table=rule["table"],
                    record_key=pk, record_key_value=row[pk], field_name=fld,
                    issue=f"Duplicate value '{row[fld]}' found in field '{fld}'",
                    severity=rule["severity"], alcoa_principle=rule.get("alcoa_principle", ""),
                    raw_value=row[fld], description=desc, how_to_fix=fix,
                ))
        return result

    def _check_referential_integrity(self, rule: dict, conn: sqlite3.Connection) -> RuleResult:
        result = RuleResult(rule["id"], rule["name"], rule["table"], "referential_integrity", rule["severity"])
        fk = rule["foreign_key"]
        ref_table = rule["references_table"]
        ref_field = rule["references_field"]
        pk = self._pk_for_table(rule["table"])
        orphans = conn.execute(f"""
            SELECT t.{pk}, t.{fk}
            FROM {rule['table']} t
            LEFT JOIN {ref_table} r ON t.{fk} = r.{ref_field}
            WHERE r.{ref_field} IS NULL AND t.{fk} IS NOT NULL
        """).fetchall()
        total = conn.execute(f"SELECT COUNT(*) FROM {rule['table']}").fetchone()[0]
        result.total_checked = total
        for row in orphans:
            desc, fix = _desc_referential_integrity(fk, row[fk], ref_table, ref_field)
            result.findings.append(Finding(
                rule_id=rule["id"], rule_name=rule["name"], table=rule["table"],
                record_key=pk, record_key_value=row[pk], field_name=fk,
                issue=f"Orphaned foreign key: '{row[fk]}' not found in {ref_table}.{ref_field}",
                severity=rule["severity"], alcoa_principle=rule.get("alcoa_principle", ""),
                raw_value=row[fk], description=desc, how_to_fix=fix,
            ))
        return result

    def _check_timestamp_sequence(self, rule: dict, conn: sqlite3.Connection) -> RuleResult:
        result = RuleResult(rule["id"], rule["name"], rule["table"], "timestamp_sequence", rule["severity"])
        pk = self._pk_for_table(rule["table"])
        start_f = rule["start_field"]
        end_f = rule["end_field"]
        rows = conn.execute(
            f"SELECT {pk}, {start_f}, {end_f} FROM {rule['table']} "
            f"WHERE {start_f} IS NOT NULL AND {end_f} IS NOT NULL"
        ).fetchall()
        result.total_checked = len(rows)
        for row in rows:
            try:
                t_start = datetime.fromisoformat(row[start_f])
                t_end   = datetime.fromisoformat(row[end_f])
                if t_end <= t_start:
                    desc, fix = _desc_timestamp_sequence(start_f, end_f, row[start_f], row[end_f])
                    result.findings.append(Finding(
                        rule_id=rule["id"], rule_name=rule["name"], table=rule["table"],
                        record_key=pk, record_key_value=row[pk],
                        field_name=f"{start_f}/{end_f}",
                        issue=f"end_timestamp ({row[end_f]}) is not after start_timestamp ({row[start_f]})",
                        severity=rule["severity"], alcoa_principle=rule.get("alcoa_principle", ""),
                        raw_value=f"{row[start_f]} -> {row[end_f]}", description=desc, how_to_fix=fix,
                    ))
            except (ValueError, TypeError):
                pass
        return result

    def _check_timestamp_within_batch(self, rule: dict, conn: sqlite3.Connection) -> RuleResult:
        result = RuleResult(rule["id"], rule["name"], rule["table"], "timestamp_within_batch", rule["severity"])
        pk        = self._pk_for_table(rule["table"])
        ts_field  = rule["timestamp_field"]
        bid_field = rule["batch_id_field"]
        batch_table = rule["batch_table"]
        b_start   = rule["batch_start_field"]
        b_end     = rule["batch_end_field"]
        rows = conn.execute(f"""
            SELECT p.{pk}, p.{bid_field}, p.{ts_field}, b.{b_start}, b.{b_end}
            FROM {rule['table']} p
            JOIN {batch_table} b ON p.{bid_field} = b.{bid_field}
            WHERE p.{ts_field} IS NOT NULL AND b.{b_start} IS NOT NULL AND b.{b_end} IS NOT NULL
        """).fetchall()
        result.total_checked = len(rows)
        for row in rows:
            try:
                t_rec   = datetime.fromisoformat(row[ts_field])
                t_start = datetime.fromisoformat(row[b_start])
                t_end   = datetime.fromisoformat(row[b_end])
                if not (t_start <= t_rec <= t_end):
                    desc, fix = _desc_timestamp_within_batch(ts_field, row[ts_field], row[b_start], row[b_end])
                    result.findings.append(Finding(
                        rule_id=rule["id"], rule_name=rule["name"], table=rule["table"],
                        record_key=pk, record_key_value=row[pk], field_name=ts_field,
                        issue=f"Recorded timestamp {row[ts_field]} is outside batch window [{row[b_start]}, {row[b_end]}]",
                        severity=rule["severity"], alcoa_principle=rule.get("alcoa_principle", ""),
                        raw_value=row[ts_field], description=desc, how_to_fix=fix,
                    ))
            except (ValueError, TypeError):
                pass
        return result

    def _check_value_in_set(self, rule: dict, conn: sqlite3.Connection) -> RuleResult:
        result = RuleResult(rule["id"], rule["name"], rule["table"], "value_in_set", rule["severity"])
        pk      = self._pk_for_table(rule["table"])
        fld     = rule["field"]
        allowed = set(rule["allowed_values"])
        rows = conn.execute(f"SELECT {pk}, {fld} FROM {rule['table']} WHERE {fld} IS NOT NULL").fetchall()
        result.total_checked = len(rows)
        for row in rows:
            if row[fld] not in allowed:
                desc, fix = _desc_value_in_set(fld, row[fld], allowed)
                result.findings.append(Finding(
                    rule_id=rule["id"], rule_name=rule["name"], table=rule["table"],
                    record_key=pk, record_key_value=row[pk], field_name=fld,
                    issue=f"Value '{row[fld]}' not in allowed set: {sorted(allowed)}",
                    severity=rule["severity"], alcoa_principle=rule.get("alcoa_principle", ""),
                    raw_value=row[fld], description=desc, how_to_fix=fix,
                ))
        return result

    def _check_numeric_range(self, rule: dict, conn: sqlite3.Connection) -> RuleResult:
        result = RuleResult(rule["id"], rule["name"], rule["table"], "numeric_range", rule["severity"])
        pk          = self._pk_for_table(rule["table"])
        fld         = rule["field"]
        min_val     = rule.get("min_value")
        max_val     = rule.get("max_value")
        filter_field = rule.get("filter_field")
        filter_value = rule.get("filter_value")

        query = f"SELECT {pk}, {fld} FROM {rule['table']} WHERE {fld} IS NOT NULL"
        params: list = []
        if filter_field and filter_value:
            query += f" AND {filter_field} = ?"
            params.append(filter_value)

        rows = conn.execute(query, params).fetchall()
        result.total_checked = len(rows)
        for row in rows:
            val = row[fld]
            if val is None:
                continue
            out_of_range = (min_val is not None and val < min_val) or (max_val is not None and val > max_val)
            if out_of_range:
                desc, fix = _desc_numeric_range(fld, val, min_val, max_val, filter_value)
                result.findings.append(Finding(
                    rule_id=rule["id"], rule_name=rule["name"], table=rule["table"],
                    record_key=pk, record_key_value=row[pk], field_name=fld,
                    issue=f"Value {val} out of acceptable range [{min_val}, {max_val}] for {filter_value or fld}",
                    severity=rule["severity"], alcoa_principle=rule.get("alcoa_principle", ""),
                    raw_value=val, description=desc, how_to_fix=fix,
                ))
        return result

    # ------------------------------------------------------------------
    # Dispatcher
    # ------------------------------------------------------------------

    _DISPATCH = {
        "completeness":           "_check_completeness",
        "uniqueness":             "_check_uniqueness",
        "referential_integrity":  "_check_referential_integrity",
        "timestamp_sequence":     "_check_timestamp_sequence",
        "timestamp_within_batch": "_check_timestamp_within_batch",
        "value_in_set":           "_check_value_in_set",
        "numeric_range":          "_check_numeric_range",
    }

    def run_all(self) -> list[RuleResult]:
        results = []
        conn = self._connect()
        try:
            for rule in self.config.get("rules", []):
                check_type  = rule.get("check_type")
                method_name = self._DISPATCH.get(check_type)
                if not method_name:
                    print(f"  [!] Unknown check_type '{check_type}' for rule {rule['id']} — skipping")
                    continue
                method = getattr(self, method_name)
                result = method(rule, conn)
                results.append(result)
                status_icon = "✓" if result.status == "PASS" else "✗"
                print(f"  [{status_icon}] {rule['id']} {rule['name']} → {result.status} ({result.failed} findings)")
        finally:
            conn.close()
        return results

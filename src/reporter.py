"""
reporter.py
Generates audit-style exception reports in CSV and HTML formats.
Dark-themed HTML with clickable expandable rows for finding descriptions and corrections.
"""

import csv
import os
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from rule_engine import RuleResult
    from anomaly_detector import AnomalyFinding


HTML_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>21 CFR Part 11 Audit Report</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #0f172a; color: #e2e8f0; min-height: 100vh; }}

  /* ── Header ──────────────────────────────────────────── */
  .hdr {{
    background: #162032; border-bottom: 2px solid #1e3a5f;
    padding: 20px 32px; display: flex; align-items: center; justify-content: space-between;
  }}
  .hdr h1 {{ font-size: 1.25em; color: #e2e8f0; font-weight: 700; }}
  .hdr .sub {{ font-size: 0.77em; color: #64748b; margin-top: 4px; }}
  .hdr .tag {{
    font-size: 0.71em; background: #1e3a5f; color: #93c5fd;
    padding: 4px 14px; border-radius: 20px; white-space: nowrap;
  }}

  /* ── Summary stat cards ──────────────────────────────── */
  .sum-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
    gap: 12px; padding: 24px 32px;
  }}
  .sc {{
    background: #1e293b; border: 1px solid #334155;
    border-radius: 10px; padding: 16px 12px; text-align: center;
  }}
  .sc .lbl {{ font-size: 0.66em; text-transform: uppercase; letter-spacing: .05em; color: #64748b; margin-bottom: 6px; }}
  .sc .val {{ font-size: 2em; font-weight: 700; line-height: 1; }}
  .sc.neutral  .val {{ color: #93c5fd; }}
  .sc.pass     .val {{ color: #4ade80; }}
  .sc.critical .val {{ color: #f87171; }}
  .sc.major    .val {{ color: #fb923c; }}
  .sc.minor    .val {{ color: #fbbf24; }}
  .sc.anomaly  .val {{ color: #c084fc; }}

  /* ── Page sections ───────────────────────────────────── */
  .wrap {{ padding: 0 32px 48px; }}
  .section {{
    background: #1e293b; border: 1px solid #334155;
    border-radius: 10px; margin-bottom: 20px; overflow: hidden;
  }}
  .sec-hdr {{
    padding: 13px 20px; border-bottom: 1px solid #334155;
    display: flex; align-items: center; justify-content: space-between;
  }}
  .sec-hdr h2 {{ font-size: 0.92em; font-weight: 700; color: #e2e8f0; }}
  .sec-hdr .pill {{
    font-size: 0.72em; background: #334155; color: #94a3b8;
    padding: 2px 10px; border-radius: 10px;
  }}

  /* ── Tables ──────────────────────────────────────────── */
  .tbl-wrap {{ overflow-x: auto; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.81em; }}
  th {{
    background: #162032; color: #64748b;
    font-size: 0.7em; text-transform: uppercase; letter-spacing: .06em;
    padding: 10px 14px; text-align: left; white-space: nowrap;
  }}
  td {{ padding: 10px 14px; border-bottom: 1px solid #253347; color: #cbd5e1; vertical-align: middle; }}
  tbody tr:last-child td {{ border-bottom: none; }}
  code {{
    background: #0f172a; color: #93c5fd;
    padding: 2px 6px; border-radius: 4px; font-size: 0.88em; word-break: break-all;
  }}
  .empty-msg {{ text-align: center; color: #4ade80; padding: 22px !important; font-size: 0.88em; }}

  /* ── Rule summary row styles ─────────────────────────── */
  .rr-pass {{ border-left: 3px solid #4ade80; }}
  .rr-fail {{ border-left: 3px solid #f87171; }}

  /* ── Clickable finding rows ──────────────────────────── */
  .dr {{ cursor: pointer; transition: background 0.1s; }}
  .dr:hover td {{ background: #1a2942 !important; }}
  .xc {{ width: 36px; text-align: center; }}
  .xi {{ color: #475569; font-size: 0.8em; display: inline-block; transition: transform 0.15s; user-select: none; }}

  /* ── Expandable detail rows ──────────────────────────── */
  .xr {{ display: none; }}
  .xr.open {{ display: table-row; }}
  .xr td {{ padding: 0 !important; border-bottom: 1px solid #253347; }}
  .xd {{
    display: grid; grid-template-columns: 1fr 1fr;
    border-left: 3px solid #3b82f6; background: #111827;
    width: 100%;
  }}
  /* min-width:0 is critical — prevents grid children from overflowing their cell */
  .xd-what {{ padding: 16px 22px; border-right: 1px solid #1e293b; min-width: 0; overflow: hidden; }}
  .xd-fix  {{ padding: 16px 22px; min-width: 0; overflow: hidden; }}
  .xd-lbl {{ font-size: 0.66em; text-transform: uppercase; letter-spacing: .06em; font-weight: 700; margin-bottom: 8px; display: block; }}
  .xd-what .xd-lbl {{ color: #64748b; }}
  .xd-fix  .xd-lbl {{ color: #4ade80; }}
  .xd-what p {{ font-size: 0.81em; color: #94a3b8; line-height: 1.6; word-wrap: break-word; overflow-wrap: break-word; white-space: normal; }}
  .xd-fix  p {{ font-size: 0.81em; color: #86efac; line-height: 1.6; word-wrap: break-word; overflow-wrap: break-word; white-space: normal; }}

  /* ── Badges ──────────────────────────────────────────── */
  .badge {{ display: inline-block; padding: 2px 9px; border-radius: 20px; font-size: 0.71em; font-weight: 700; color: #fff; letter-spacing: .03em; }}
  .badge-critical {{ background: #dc2626; }}
  .badge-major    {{ background: #ea580c; }}
  .badge-minor    {{ background: #ca8a04; }}
  .badge-pass     {{ background: #16a34a; }}
  .badge-fail     {{ background: #dc2626; }}
  .alcoa-tag {{ font-size: 0.67em; background: #1e3a5f; color: #93c5fd; padding: 2px 7px; border-radius: 4px; white-space: nowrap; }}

  /* ── Quality / passed section ────────────────────────── */
  .quality-wrap {{ padding: 20px 20px 4px; }}
  .qs-row {{ display: flex; align-items: center; gap: 28px; margin-bottom: 20px; flex-wrap: wrap; }}
  .qs-score {{ font-size: 3.6em; font-weight: 800; color: #4ade80; line-height: 1; white-space: nowrap; }}
  .qs-pct   {{ font-size: 0.4em; color: #64748b; vertical-align: top; margin-top: 10px; display: inline-block; }}
  .qs-info  {{ flex: 1; min-width: 200px; }}
  .qs-label {{ font-size: 0.78em; font-weight: 600; color: #94a3b8; margin-bottom: 8px; }}
  .qs-track {{ background: #1e293b; border: 1px solid #334155; border-radius: 20px; height: 10px; overflow: hidden; max-width: 420px; }}
  .qs-fill  {{ background: linear-gradient(90deg, #4ade80, #22d3ee); height: 100%; border-radius: 20px; }}
  .qs-sub   {{ font-size: 0.73em; color: #475569; margin-top: 7px; }}
  .pc-grid  {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 10px; margin-bottom: 20px; }}
  .pc {{
    background: #0d2218; border: 1px solid #14532d;
    border-radius: 8px; padding: 12px 14px;
    display: flex; gap: 10px; align-items: flex-start;
  }}
  .pc-chk  {{ color: #4ade80; font-size: 1.1em; font-weight: 900; flex-shrink: 0; margin-top: 1px; }}
  .pc-rid  {{ font-size: 0.62em; color: #475569; font-weight: 700; margin-bottom: 2px; letter-spacing: .04em; }}
  .pc-name {{ font-size: 0.78em; font-weight: 600; color: #e2e8f0; margin-bottom: 3px; }}
  .pc-desc {{ font-size: 0.72em; color: #4ade80; line-height: 1.4; margin-bottom: 4px; }}
  .pc-cnt  {{ font-size: 0.67em; color: #334155; color: #4b5563; }}
  .pc-none {{ font-size: 0.82em; color: #64748b; text-align: center; padding: 24px; }}

  /* ── Footer ──────────────────────────────────────────── */
  .footer {{ text-align: center; font-size: 0.72em; color: #334155; padding: 12px 0 36px; }}

  /* ── Custom scrollbars (always visible on all browsers) ─ */
  ::-webkit-scrollbar {{ width: 8px; height: 8px; }}
  ::-webkit-scrollbar-track {{ background: #0f172a; }}
  ::-webkit-scrollbar-thumb {{ background: #334155; border-radius: 4px; }}
  ::-webkit-scrollbar-thumb:hover {{ background: #475569; }}
  * {{ scrollbar-width: thin; scrollbar-color: #334155 #0f172a; }}
</style>
</head>
<body>

<div class="hdr">
  <div>
    <h1>21 CFR Part 11 &mdash; Data Integrity Audit Report</h1>
    <div class="sub">Dataset: {dataset_name} &nbsp;&middot;&nbsp; Run: {run_timestamp} &nbsp;&middot;&nbsp; Operator: SYSTEM</div>
  </div>
  <span class="tag">{verdict}</span>
</div>

<div class="sum-grid">
  <div class="sc neutral">  <div class="lbl">Records Checked</div><div class="val">{total_checked}</div></div>
  <div class="sc pass">     <div class="lbl">Passed</div>         <div class="val">{total_passed}</div></div>
  <div class="sc critical"> <div class="lbl">Failed</div>         <div class="val">{total_failed}</div></div>
  <div class="sc critical"> <div class="lbl">Critical</div>       <div class="val">{count_critical}</div></div>
  <div class="sc major">    <div class="lbl">Major</div>          <div class="val">{count_major}</div></div>
  <div class="sc minor">    <div class="lbl">Minor</div>          <div class="val">{count_minor}</div></div>
  <div class="sc anomaly">  <div class="lbl">ML Anomalies</div>   <div class="val">{count_anomalies}</div></div>
</div>

<div class="wrap">

  <div class="section">
    <div class="sec-hdr">
      <h2>Rule Execution Summary</h2>
      <span class="pill">{rules_run} rules</span>
    </div>
    <div class="tbl-wrap">
      <table>
        <thead><tr>
          <th>Rule ID</th><th>Rule Name</th><th>Table</th><th>Check Type</th>
          <th>Severity</th><th>Checked</th><th>Failed</th><th>Status</th>
        </tr></thead>
        <tbody>{rule_summary_rows}</tbody>
      </table>
    </div>
  </div>

  <div class="section">
    <div class="sec-hdr">
      <h2>&#10003; Passed Checks &amp; Data Quality</h2>
      <span class="pill">{passed_count} of {rules_run} rules passed</span>
    </div>
    <div class="quality-wrap">
      <div class="qs-row">
        <div class="qs-score">{quality_pct}<span class="qs-pct">%</span></div>
        <div class="qs-info">
          <div class="qs-label">Overall Data Quality Score</div>
          <div class="qs-track"><div class="qs-fill" style="width:{quality_pct}%"></div></div>
          <div class="qs-sub">{total_passed} of {total_checked} record–field checks passed &nbsp;&middot;&nbsp; {total_findings} exceptions found</div>
        </div>
      </div>
      <div class="pc-grid">{passed_cards}</div>
    </div>
  </div>

  <div class="section">
    <div class="sec-hdr">
      <h2>Exception Findings</h2>
      <span class="pill">{total_findings} total &nbsp;&middot;&nbsp; click any row for explanation &amp; fix</span>
    </div>
    <div class="tbl-wrap">
      <table>
        <thead><tr>
          <th>Rule ID</th><th>Table</th><th>Record Key</th><th>Field</th>
          <th>Issue</th><th>Raw Value</th><th>Severity</th><th>ALCOA+</th><th></th>
        </tr></thead>
        <tbody>{findings_rows}</tbody>
      </table>
    </div>
  </div>

  <div class="section">
    <div class="sec-hdr">
      <h2>ML Anomaly Detection Findings</h2>
      <span class="pill">{count_anomalies} flagged &nbsp;&middot;&nbsp; click any row for explanation &amp; fix</span>
    </div>
    <div class="tbl-wrap">
      <table>
        <thead><tr>
          <th>Record ID</th><th>Batch ID</th><th>Operator</th><th>Parameter</th>
          <th>Value</th><th>Unit</th><th>Recorded At</th><th>Score</th><th>Severity</th><th></th>
        </tr></thead>
        <tbody>{anomaly_rows}</tbody>
      </table>
    </div>
  </div>

</div>

<div class="footer">PharmAudit Toolkit v2.0 &nbsp;&middot;&nbsp; {run_timestamp} &nbsp;&middot;&nbsp; ALCOA+ checks</div>

<script>
function tog(id) {{
  var row  = document.getElementById(id);
  var icon = document.getElementById(id + 'i');
  var open = row.classList.toggle('open');
  icon.textContent = open ? '▼' : '▶';
}}
</script>
</body>
</html>
"""


def _severity_badge(severity: str) -> str:
    return f'<span class="badge badge-{severity}">{severity.upper()}</span>'


def _verdict(total_failed: int) -> str:
    """Header text. Never claims compliance: passing these rules does not prove it."""
    if total_failed == 0:
        return "No rule violations found"
    return f"{total_failed} rule violation{'s' if total_failed != 1 else ''} found"


def _status_badge(status: str) -> str:
    cls = "badge-pass" if status == "PASS" else "badge-fail"
    return f'<span class="badge {cls}">{status}</span>'


def generate_reports(
    rule_results: "list[RuleResult]",
    anomaly_findings: "list[AnomalyFinding]",
    dataset_name: str,
    output_dir: str,
) -> tuple[str, str]:
    os.makedirs(output_dir, exist_ok=True)
    run_ts  = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    safe_ts = run_ts.replace(":", "-")

    all_findings = [f for r in rule_results for f in r.findings]

    total_checked  = sum(r.total_checked for r in rule_results)
    total_failed   = sum(r.failed for r in rule_results)
    total_passed   = total_checked - total_failed
    count_critical = sum(1 for f in all_findings if f.severity == "critical")
    count_major    = sum(1 for f in all_findings if f.severity == "major")
    count_minor    = sum(1 for f in all_findings if f.severity == "minor")

    # ── CSV ──────────────────────────────────────────────────────────────────
    csv_path = os.path.join(output_dir, f"audit_exceptions_{safe_ts}.csv")
    with open(csv_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "# AUDIT REPORT SUMMARY",
            f"Dataset: {dataset_name}", f"Run: {run_ts}",
            f"Total Checked: {total_checked}", f"Total Failed: {total_failed}",
            f"Critical: {count_critical}", f"Major: {count_major}",
            f"Minor: {count_minor}", f"ML Anomalies: {len(anomaly_findings)}",
        ])
        w.writerow([])
        w.writerow(["rule_id", "rule_name", "table", "record_key_value", "field_name",
                    "issue", "raw_value", "severity", "alcoa_principle", "description", "how_to_fix"])
        for f in all_findings:
            w.writerow([
                f.rule_id, f.rule_name, f.table, f.record_key_value,
                f.field_name, f.issue, f.raw_value, f.severity, f.alcoa_principle,
                f.description, f.how_to_fix,
            ])
        w.writerow([])
        w.writerow(["# ML ANOMALY FINDINGS"])
        w.writerow(["record_id", "batch_id", "operator_id", "parameter_name", "value",
                    "unit", "recorded_at", "anomaly_score", "severity", "source", "description", "how_to_fix"])
        for a in anomaly_findings:
            w.writerow([
                a.record_id, a.batch_id, a.operator_id, a.parameter_name,
                a.value, a.unit, a.recorded_at, round(a.anomaly_score, 4),
                a.severity, a.source, a.description, a.how_to_fix,
            ])

    # ── Quality / passed section ──────────────────────────────────────────────
    _CHECK_DESC = {
        "completeness":           "All required fields are populated — no NULL or empty values",
        "uniqueness":             "No duplicate identifiers found — every record is uniquely addressable",
        "referential_integrity":  "All foreign keys resolve to valid parent records",
        "timestamp_sequence":     "All timestamps are in chronologically correct order",
        "timestamp_within_batch": "All parameter readings fall within their batch active window",
        "value_in_set":           "All status/category values are from the approved controlled vocabulary",
        "numeric_range":          "All numeric measurements are within the defined specification range",
    }

    passed_rules  = [r for r in rule_results if r.status == "PASS"]
    passed_count  = len(passed_rules)
    quality_pct   = int(100 * total_passed / max(total_checked, 1))

    passed_cards = ""
    for r in passed_rules:
        desc = _CHECK_DESC.get(r.check_type, r.check_type)
        passed_cards += (
            f'<div class="pc">'
            f'<div class="pc-chk">&#10003;</div>'
            f'<div>'
            f'<div class="pc-rid">{r.rule_id}</div>'
            f'<div class="pc-name">{r.rule_name}</div>'
            f'<div class="pc-desc">{desc}</div>'
            f'<div class="pc-cnt">{r.total_checked} records checked &mdash; 0 issues</div>'
            f'</div></div>'
        )
    if not passed_cards:
        passed_cards = '<div class="pc-none">All rules found issues. Review the exception table below.</div>'

    # ── HTML — rule summary ───────────────────────────────────────────────────
    rule_summary_rows = ""
    for r in rule_results:
        row_cls = "rr-pass" if r.status == "PASS" else "rr-fail"
        rule_summary_rows += (
            f'<tr class="{row_cls}">'
            f'<td>{r.rule_id}</td><td>{r.rule_name}</td><td>{r.table}</td><td>{r.check_type}</td>'
            f'<td>{_severity_badge(r.severity)}</td>'
            f'<td>{r.total_checked}</td><td>{r.failed}</td>'
            f'<td>{_status_badge(r.status)}</td>'
            f'</tr>'
        )

    # ── HTML — exception findings (expandable rows) ───────────────────────────
    _SEV = {"critical": 3, "major": 2, "minor": 1}
    findings_rows = ""
    for idx, f in enumerate(sorted(all_findings, key=lambda x: (-_SEV[x.severity], x.rule_id))):
        rid = f"f{idx}"
        findings_rows += (
            f'<tr class="dr" onclick="tog(\'{rid}\')">'
            f'<td>{f.rule_id}</td><td>{f.table}</td>'
            f'<td><code>{f.record_key_value}</code></td>'
            f'<td>{f.field_name}</td>'
            f'<td>{f.issue}</td>'
            f'<td><code>{f.raw_value}</code></td>'
            f'<td>{_severity_badge(f.severity)}</td>'
            f'<td><span class="alcoa-tag">{f.alcoa_principle}</span></td>'
            f'<td class="xc"><span class="xi" id="{rid}i">&#9654;</span></td>'
            f'</tr>'
            f'<tr id="{rid}" class="xr"><td colspan="9">'
            f'<div class="xd">'
            f'<div class="xd-what"><span class="xd-lbl">What this means</span><p>{f.description}</p></div>'
            f'<div class="xd-fix"><span class="xd-lbl">How to correct it</span><p>{f.how_to_fix}</p></div>'
            f'</div></td></tr>'
        )
    if not findings_rows:
        findings_rows = '<tr><td colspan="9" class="empty-msg">No findings — all checks passed ✓</td></tr>'

    # ── HTML — anomaly rows (expandable) ─────────────────────────────────────
    anomaly_rows = ""
    for idx, a in enumerate(anomaly_findings):
        rid = f"a{idx}"
        anomaly_rows += (
            f'<tr class="dr" onclick="tog(\'{rid}\')">'
            f'<td><code>{a.record_id}</code></td><td>{a.batch_id}</td>'
            f'<td>{a.operator_id}</td><td>{a.parameter_name}</td>'
            f'<td><strong>{a.value}</strong></td><td>{a.unit}</td><td>{a.recorded_at}</td>'
            f'<td>{round(a.anomaly_score, 4)}</td>'
            f'<td>{_severity_badge(a.severity)}</td>'
            f'<td class="xc"><span class="xi" id="{rid}i">&#9654;</span></td>'
            f'</tr>'
            f'<tr id="{rid}" class="xr"><td colspan="10">'
            f'<div class="xd">'
            f'<div class="xd-what"><span class="xd-lbl">What this means</span><p>{a.description}</p></div>'
            f'<div class="xd-fix"><span class="xd-lbl">How to correct it</span><p>{a.how_to_fix}</p></div>'
            f'</div></td></tr>'
        )
    if not anomaly_rows:
        anomaly_rows = '<tr><td colspan="10" class="empty-msg">No anomalies detected ✓</td></tr>'

    html_content = HTML_TEMPLATE.format(
        dataset_name=dataset_name,
        run_timestamp=run_ts,
        total_checked=total_checked,
        total_passed=total_passed,
        total_failed=total_failed,
        verdict=_verdict(total_failed),
        count_critical=count_critical,
        count_major=count_major,
        count_minor=count_minor,
        count_anomalies=len(anomaly_findings),
        total_findings=len(all_findings),
        rules_run=len(rule_results),
        passed_count=passed_count,
        quality_pct=quality_pct,
        passed_cards=passed_cards,
        rule_summary_rows=rule_summary_rows,
        findings_rows=findings_rows,
        anomaly_rows=anomaly_rows,
    )

    html_path = os.path.join(output_dir, f"audit_report_{safe_ts}.html")
    with open(html_path, "w") as f:
        f.write(html_content)

    return csv_path, html_path

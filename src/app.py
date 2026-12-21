"""
app.py
Flask web interface for PharmAudit.
Accepts CSV, Excel, PDF, and image uploads; runs the full audit pipeline; serves the HTML report.
"""

import os
import sys
import uuid
import yaml
from flask import Flask, request, render_template, send_from_directory, jsonify
from werkzeug.utils import secure_filename

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "src"))

from ingester import ingest_file
from rule_engine import RuleEngine
from anomaly_detector import AnomalyDetector
from reporter import generate_reports

CONFIG_PATH  = os.path.join(PROJECT_ROOT, "config", "validation_rules.yaml")
REPORTS_DIR  = os.path.join(PROJECT_ROOT, "reports")
UPLOAD_DIR   = os.path.join(PROJECT_ROOT, "uploads")

ALLOWED_EXT = {"csv", "xlsx", "xls", "pdf", "png", "jpg", "jpeg", "gif", "webp", "tiff", "bmp"}

app = Flask(__name__, template_folder=os.path.join(PROJECT_ROOT, "templates"))
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB

os.makedirs(REPORTS_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)


def _allowed(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXT


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/audit", methods=["POST"])
def audit():
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]
    if not file.filename or not _allowed(file.filename):
        return jsonify({"error": "Unsupported file type. Accepted: CSV, Excel, PDF, PNG, JPG, WEBP"}), 400

    run_id      = uuid.uuid4().hex
    filename    = secure_filename(file.filename)
    upload_path = os.path.join(UPLOAD_DIR, f"{run_id}_{filename}")
    db_path     = os.path.join(UPLOAD_DIR, f"{run_id}.db")

    file.save(upload_path)
    try:
        provider = request.form.get("provider", "anthropic").strip() or "anthropic"
        api_key  = request.form.get("api_key", "").strip() or None
        ingest_info = ingest_file(upload_path, db_path, provider=provider, api_key=api_key)

        with open(CONFIG_PATH) as f:
            config = yaml.safe_load(f)

        engine         = RuleEngine(CONFIG_PATH, db_path)
        rule_results   = engine.run_all()
        detector       = AnomalyDetector(config, db_path)
        anomaly_findings = detector.detect()

        _, html_path = generate_reports(
            rule_results,
            anomaly_findings,
            dataset_name=file.filename,
            output_dir=REPORTS_DIR,
        )

        total_findings = sum(r.failed for r in rule_results)
        critical = sum(1 for r in rule_results for f in r.findings if f.severity == "critical")
        major    = sum(1 for r in rule_results for f in r.findings if f.severity == "major")
        minor    = sum(1 for r in rule_results for f in r.findings if f.severity == "minor")

        return jsonify({
            "report_url": f"/reports/{os.path.basename(html_path)}",
            "ingested": ingest_info,
            "summary": {
                "rules_run":      len(rule_results),
                "total_findings": total_findings,
                "critical":       critical,
                "major":          major,
                "minor":          minor,
                "anomalies":      len(anomaly_findings),
            },
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        for path in [upload_path, db_path]:
            if os.path.exists(path):
                os.remove(path)


@app.route("/reports/<filename>")
def serve_report(filename):
    return send_from_directory(REPORTS_DIR, filename)


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1", port=5001)

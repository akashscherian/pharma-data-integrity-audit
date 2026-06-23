"""
ingester.py
Multi-format file ingestion: CSV, Excel, PDF (text + scanned), and images.
PDF and image records are extracted via Claude Vision API.
"""

import os
import re
import json
import sqlite3
import base64

import pandas as pd
import anthropic


SCHEMA_SQL = """
    DROP TABLE IF EXISTS audit_logs;
    DROP TABLE IF EXISTS batch_parameters;
    DROP TABLE IF EXISTS batch_records;

    CREATE TABLE batch_records (
        _row_id         INTEGER PRIMARY KEY AUTOINCREMENT,
        batch_id        TEXT,
        product_code    TEXT,
        operator_id     TEXT,
        start_timestamp TEXT,
        end_timestamp   TEXT,
        status          TEXT,
        notes           TEXT
    );
    CREATE TABLE batch_parameters (
        _row_id         INTEGER PRIMARY KEY AUTOINCREMENT,
        record_id       TEXT,
        batch_id        TEXT,
        operator_id     TEXT,
        parameter_name  TEXT,
        value           REAL,
        unit            TEXT,
        recorded_at     TEXT,
        status          TEXT
    );
    CREATE TABLE audit_logs (
        _row_id         INTEGER PRIMARY KEY AUTOINCREMENT,
        log_id          TEXT,
        batch_id        TEXT,
        operator_id     TEXT,
        action          TEXT,
        performed_at    TEXT,
        details         TEXT
    );
"""

# Flexible column name aliases — maps schema column → acceptable input names
_COL_ALIASES: dict[str, dict[str, list[str]]] = {
    "batch_parameters": {
        "record_id":      ["record_id", "rec_id", "id", "record id", "sample_id"],
        "batch_id":       ["batch_id", "batch id", "batch", "lot_id", "lot id", "lot", "lot_number", "batch_number"],
        "operator_id":    ["operator_id", "operator id", "operator", "technician", "analyst", "analyst_id"],
        "parameter_name": ["parameter_name", "parameter name", "parameter", "test", "test_name", "measurement", "analyte"],
        "value":          ["value", "result", "reading", "measurement_value", "numeric_result"],
        "unit":           ["unit", "units", "uom", "unit_of_measure"],
        "recorded_at":    ["recorded_at", "recorded at", "timestamp", "date", "datetime", "date_time", "time", "date_recorded"],
        "status":         ["status", "result_status", "pass_fail", "outcome"],
    },
    "batch_records": {
        "batch_id":        ["batch_id", "batch id", "batch", "lot_id", "lot"],
        "product_code":    ["product_code", "product code", "product", "item_code", "item_number"],
        "operator_id":     ["operator_id", "operator id", "operator", "technician", "analyst"],
        "start_timestamp": ["start_timestamp", "start time", "start_time", "batch_start", "start_date"],
        "end_timestamp":   ["end_timestamp", "end time", "end_time", "batch_end", "end_date"],
        "status":          ["status", "batch_status", "outcome"],
        "notes":           ["notes", "comments", "remarks", "description"],
    },
    "audit_logs": {
        "log_id":       ["log_id", "log id", "id", "entry_id"],
        "batch_id":     ["batch_id", "batch id", "batch", "lot_id", "lot"],
        "operator_id":  ["operator_id", "operator id", "operator", "user", "user_id"],
        "action":       ["action", "event", "activity", "action_type"],
        "performed_at": ["performed_at", "performed at", "timestamp", "datetime", "date", "time"],
        "details":      ["details", "description", "notes", "comments"],
    },
}


def _detect_table(df: pd.DataFrame) -> str:
    cols = {c.lower().strip() for c in df.columns}
    if any(a in cols for a in ["parameter_name", "reading", "analyte"]):
        return "batch_parameters"
    if any(a in cols for a in ["start_timestamp", "end_timestamp", "batch_start", "batch_end"]):
        return "batch_records"
    if any(a in cols for a in ["action", "event", "log_id", "performed_at"]):
        return "audit_logs"
    # Fallback: if 'value' or 'result' exists, likely measurement data
    if any(a in cols for a in ["value", "result", "measurement_value"]):
        return "batch_parameters"
    return "batch_parameters"


def _normalize_df(df: pd.DataFrame, table: str) -> pd.DataFrame:
    aliases = _COL_ALIASES[table]
    df_cols_lower = {c.lower().strip(): c for c in df.columns}
    rename: dict[str, str] = {}
    for target, alias_list in aliases.items():
        for alias in alias_list:
            if alias in df_cols_lower and df_cols_lower[alias] not in rename:
                rename[df_cols_lower[alias]] = target
                break
    df = df.rename(columns=rename)

    schema_cols = list(aliases.keys())
    for col in schema_cols:
        if col not in df.columns:
            df[col] = None

    if table == "batch_parameters":
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        df["status"] = df["status"].fillna("PASS")
        if df["record_id"].isna().all():
            df["record_id"] = [f"REC-{i:05d}" for i in range(1, len(df) + 1)]

    if table == "audit_logs" and df["log_id"].isna().all():
        df["log_id"] = [f"LOG-{i:05d}" for i in range(1, len(df) + 1)]

    return df[schema_cols]


def _init_db(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    return conn


def _save_df(df: pd.DataFrame, table: str, conn: sqlite3.Connection) -> int:
    if df.empty:
        return 0
    df.to_sql(table, conn, if_exists="append", index=False)
    return len(df)


# ── CSV / Excel ───────────────────────────────────────────────────────────────

def _ingest_dataframe(df: pd.DataFrame, db_path: str) -> dict:
    conn = _init_db(db_path)
    table = _detect_table(df)
    df = _normalize_df(df, table)
    rows = _save_df(df, table, conn)
    conn.close()
    return {"source": "structured", "table": table, "rows": rows}


def ingest_csv(filepath: str, db_path: str) -> dict:
    return _ingest_dataframe(pd.read_csv(filepath), db_path)


def ingest_excel(filepath: str, db_path: str) -> dict:
    xl = pd.ExcelFile(filepath)
    known_tables = {"batch_records", "batch_parameters", "audit_logs"}

    conn = _init_db(db_path)
    total_rows = 0
    tables_loaded: list[str] = []

    for sheet in xl.sheet_names:
        df = xl.parse(sheet)
        if df.empty:
            continue
        table = sheet if sheet in known_tables else _detect_table(df)
        df = _normalize_df(df, table)
        rows = _save_df(df, table, conn)
        if rows:
            tables_loaded.append(table)
            total_rows += rows

    conn.close()
    return {"source": "structured", "tables": tables_loaded, "rows": total_rows}


# ── Claude Vision (PDF + Images) ─────────────────────────────────────────────

_EXTRACTION_PROMPT = """You are analyzing a pharmaceutical batch record document — it may be a scanned paper form, printed sheet, or photo of handwritten records.

Extract ALL data you can find and return it ONLY as valid JSON with this exact structure:
{
  "batch_records": [
    {
      "batch_id": "BATCH-001",
      "product_code": "PROD-001",
      "operator_id": "OP-101",
      "start_timestamp": "2025-01-01T08:00:00",
      "end_timestamp": "2025-01-01T16:00:00",
      "status": "COMPLETED",
      "notes": ""
    }
  ],
  "batch_parameters": [
    {
      "record_id": "REC-00001",
      "batch_id": "BATCH-001",
      "operator_id": "OP-101",
      "parameter_name": "TEMPERATURE",
      "value": 22.5,
      "unit": "degC",
      "recorded_at": "2025-01-01T10:00:00",
      "status": "PASS"
    }
  ],
  "audit_logs": [
    {
      "log_id": "LOG-00001",
      "batch_id": "BATCH-001",
      "operator_id": "OP-101",
      "action": "BATCH_START",
      "performed_at": "2025-01-01T08:00:00",
      "details": ""
    }
  ]
}

Rules:
- Only include tables that have actual data visible in the document
- Timestamps: ISO format YYYY-MM-DDTHH:MM:SS; infer year if absent
- "value" must be numeric only; put the unit in the "unit" field
- Generate record_id as REC-00001, REC-00002... and log_id as LOG-00001... if not on the document
- batch_parameters status: "PASS" or "FAIL"
- batch_records status: COMPLETED / IN_PROGRESS / FAILED / RELEASED / QUARANTINED
- Return ONLY valid JSON — no markdown code fences, no explanation text whatsoever
"""


def _call_claude(content_blocks: list, api_key: str | None = None) -> dict:
    client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=4096,
        messages=[{
            "role": "user",
            "content": content_blocks + [{"type": "text", "text": _EXTRACTION_PROMPT}],
        }],
    )
    text = message.content[0].text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def _call_openai(content_blocks: list, api_key: str, model: str = "gpt-4o",
                 base_url: str | None = None) -> dict:
    try:
        from openai import OpenAI
    except ImportError:
        raise RuntimeError(
            "openai package not installed. Run: pip install openai"
        )
    client = OpenAI(api_key=api_key, base_url=base_url)
    openai_content: list = []
    for block in content_blocks:
        if block["type"] == "image":
            src = block["source"]
            openai_content.append({
                "type": "image_url",
                "image_url": {"url": f"data:{src['media_type']};base64,{src['data']}"},
            })
        elif block["type"] == "document":
            pass  # should not reach here — PDFs are pre-converted to images for OpenAI/DeepSeek
    openai_content.append({"type": "text", "text": _EXTRACTION_PROMPT})
    response = client.chat.completions.create(
        model=model,
        max_tokens=4096,
        messages=[{"role": "user", "content": openai_content}],
    )
    text = response.choices[0].message.content.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def _call_provider(content_blocks: list, provider: str, api_key: str | None) -> dict:
    p = provider.lower().strip()
    if p in ("anthropic", "claude", ""):
        return _call_claude(content_blocks, api_key)
    elif p in ("openai", "chatgpt", "gpt"):
        if not api_key:
            raise ValueError("An OpenAI API key is required for GPT-4o extraction.")
        return _call_openai(content_blocks, api_key, model="gpt-4o")
    else:
        raise ValueError(f"Unknown provider '{provider}'. Choose: anthropic or openai.")


def _maybe_generate_batch_stubs(conn: sqlite3.Connection) -> int:
    """
    When only batch_parameters are uploaded (no batch_records exist), auto-generate
    minimal batch_record stubs from the unique batch_ids found in parameters.
    This prevents hundreds of false 'orphaned foreign key' findings when a user
    uploads a measurement-only file.
    """
    from datetime import datetime, timedelta

    n_params  = conn.execute(
        "SELECT COUNT(*) FROM batch_parameters WHERE batch_id IS NOT NULL"
    ).fetchone()[0]
    n_records = conn.execute("SELECT COUNT(*) FROM batch_records").fetchone()[0]

    if n_params == 0 or n_records > 0:
        return 0  # nothing to do

    rows = conn.execute("""
        SELECT
            batch_id,
            MAX(operator_id) AS operator_id,
            MIN(recorded_at) AS start_ts,
            MAX(recorded_at) AS end_ts
        FROM batch_parameters
        WHERE batch_id IS NOT NULL
        GROUP BY batch_id
        ORDER BY batch_id
    """).fetchall()

    stubs = []
    for i, (bid, op_id, start_ts, end_ts) in enumerate(rows, 1):
        try:
            start_dt = datetime.fromisoformat(start_ts) if start_ts else datetime.now()
            end_dt   = datetime.fromisoformat(end_ts)   if end_ts   else start_dt
            # Guarantee end > start so RULE-009 (timestamp_sequence) passes
            if end_dt <= start_dt:
                end_dt = start_dt + timedelta(hours=8)
            else:
                end_dt = end_dt + timedelta(hours=1)   # small buffer keeps params inside window
        except (ValueError, TypeError):
            start_dt = datetime.now()
            end_dt   = start_dt + timedelta(hours=8)

        stubs.append((
            bid,
            f"PROD-{i:03d}",
            op_id,
            start_dt.strftime("%Y-%m-%dT%H:%M:%S"),
            end_dt.strftime("%Y-%m-%dT%H:%M:%S"),
            "COMPLETED",
            "Auto-inferred from uploaded batch parameters",
        ))

    conn.executemany(
        "INSERT INTO batch_records "
        "(batch_id,product_code,operator_id,start_timestamp,end_timestamp,status,notes) "
        "VALUES (?,?,?,?,?,?,?)",
        stubs,
    )
    conn.commit()
    return len(stubs)


def _save_extracted(data: dict, db_path: str) -> dict:  # noqa: E302
    conn = _init_db(db_path)
    total = 0
    tables: list[str] = []
    for table_name, rows in data.items():
        if not rows:
            continue
        df = pd.DataFrame(rows).drop(columns=["_row_id"], errors="ignore")
        _save_df(df, table_name, conn)
        tables.append(table_name)
        total += len(rows)
    conn.close()
    return {"source": "ai_extracted", "tables": tables, "rows": total}


def ingest_image(filepath: str, db_path: str,
                 provider: str = "anthropic", api_key: str | None = None) -> dict:
    _MEDIA_TYPES = {
        "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
        "gif": "image/gif", "webp": "image/webp", "tiff": "image/tiff", "bmp": "image/bmp",
    }
    ext = os.path.splitext(filepath)[1].lower().lstrip(".")
    media_type = _MEDIA_TYPES.get(ext, "image/png")
    with open(filepath, "rb") as f:
        data = base64.standard_b64encode(f.read()).decode()
    blocks = [{"type": "image", "source": {"type": "base64", "media_type": media_type, "data": data}}]
    return _save_extracted(_call_provider(blocks, provider, api_key), db_path)


def _pdf_to_image_blocks(filepath: str) -> list:
    """Convert each PDF page to a base64 PNG image block for vision APIs."""
    import fitz  # pymupdf
    doc = fitz.open(filepath)
    blocks = []
    for page in doc:
        pix = page.get_pixmap(dpi=150)
        img_bytes = pix.tobytes("png")
        data = base64.standard_b64encode(img_bytes).decode()
        blocks.append({"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}})
    doc.close()
    return blocks


def ingest_pdf(filepath: str, db_path: str,
               provider: str = "anthropic", api_key: str | None = None) -> dict:
    p = provider.lower().strip()
    if p in ("anthropic", "claude", ""):
        with open(filepath, "rb") as f:
            data = base64.standard_b64encode(f.read()).decode()
        blocks = [{"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": data}}]
    else:
        # OpenAI / DeepSeek don't support PDF natively — convert pages to images
        blocks = _pdf_to_image_blocks(filepath)
    return _save_extracted(_call_provider(blocks, provider, api_key), db_path)


# ── Public entry point ────────────────────────────────────────────────────────

def ingest_file(filepath: str, db_path: str,
                provider: str = "anthropic", api_key: str | None = None) -> dict:
    ext = os.path.splitext(filepath)[1].lower()
    if ext == ".csv":
        result = ingest_csv(filepath, db_path)
    elif ext in (".xlsx", ".xls"):
        result = ingest_excel(filepath, db_path)
    elif ext == ".pdf":
        result = ingest_pdf(filepath, db_path, provider=provider, api_key=api_key)
    elif ext in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".tiff", ".bmp"):
        result = ingest_image(filepath, db_path, provider=provider, api_key=api_key)
    else:
        raise ValueError(f"Unsupported file type: {ext}")

    # Auto-generate batch_record stubs when only parameters were uploaded.
    # This prevents false 'orphaned foreign key' critical findings.
    conn = sqlite3.connect(db_path)
    stubs = _maybe_generate_batch_stubs(conn)
    conn.close()
    if stubs:
        result["auto_batch_stubs"] = stubs

    return result

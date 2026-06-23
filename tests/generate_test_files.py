"""
generate_test_files.py
Creates sample PDFs and images that simulate pharmaceutical batch records.
Run: /usr/local/bin/python3 tests/generate_test_files.py
"""

import os
import random
import math
from datetime import datetime, timedelta

from reportlab.lib.pagesizes import A4, letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm, mm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

from PIL import Image, ImageDraw, ImageFont

OUT_PDF = os.path.join(os.path.dirname(__file__), "sample_pdfs")
OUT_IMG = os.path.join(os.path.dirname(__file__), "sample_images")
os.makedirs(OUT_PDF, exist_ok=True)
os.makedirs(OUT_IMG, exist_ok=True)

# ── Colour palette ────────────────────────────────────────────────────────────
C_NAVY   = colors.HexColor("#1a3a5c")
C_BLUE   = colors.HexColor("#2563eb")
C_LBLUE  = colors.HexColor("#dbeafe")
C_GREEN  = colors.HexColor("#166534")
C_LGREEN = colors.HexColor("#dcfce7")
C_GREY   = colors.HexColor("#f1f5f9")
C_DGREY  = colors.HexColor("#64748b")
C_RED    = colors.HexColor("#dc2626")
C_LRED   = colors.HexColor("#fee2e2")
C_BLACK  = colors.black
C_WHITE  = colors.white


def _header_style():
    return ParagraphStyle("hdr", fontName="Helvetica-Bold", fontSize=14,
                          textColor=C_WHITE, alignment=TA_CENTER)


def _sub_style():
    return ParagraphStyle("sub", fontName="Helvetica", fontSize=8,
                          textColor=C_WHITE, alignment=TA_CENTER)


def _label_style():
    return ParagraphStyle("lbl", fontName="Helvetica-Bold", fontSize=8,
                          textColor=C_NAVY)


def _val_style():
    return ParagraphStyle("val", fontName="Helvetica", fontSize=9,
                          textColor=C_BLACK)


def _section_style():
    return ParagraphStyle("sec", fontName="Helvetica-Bold", fontSize=10,
                          textColor=C_WHITE)


def _make_header_table(title: str, doc_no: str, version: str, page: str):
    logo_cell = Paragraph("PHARMA<br/><font size='7'>CORP</font>",
                           ParagraphStyle("logo", fontName="Helvetica-Bold",
                                          fontSize=16, textColor=C_WHITE,
                                          alignment=TA_CENTER))
    title_para = Paragraph(title, _header_style())
    sub_para   = Paragraph(f"Document No: {doc_no} &nbsp; Rev: {version} &nbsp; Page: {page}",
                           _sub_style())

    t = Table(
        [[logo_cell, [title_para, sub_para]]],
        colWidths=["20%", "80%"]
    )
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C_NAVY),
        ("VALIGN",     (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING",  (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING",   (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 10),
    ]))
    return t


def _section_bar(text: str, width):
    t = Table([[Paragraph(text, _section_style())]], colWidths=[width])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C_BLUE),
        ("LEFTPADDING",  (0, 0), (-1, -1), 8),
        ("TOPPADDING",   (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 5),
    ]))
    return t


def _info_row(pairs: list[tuple[str, str]], col_widths):
    """Renders label/value pairs as a shaded info row."""
    cells = []
    for label, value in pairs:
        cells.append([
            Paragraph(label, _label_style()),
            Paragraph(value, _val_style()),
        ])
    # flatten into 1 row: [lbl, val, lbl, val, ...]
    row = []
    for c in cells:
        row.extend(c)
    t = Table([row], colWidths=col_widths)
    t.setStyle(TableStyle([
        ("BACKGROUND",   (0, 0), (-1, -1), C_GREY),
        ("GRID",         (0, 0), (-1, -1), 0.5, C_DGREY),
        ("LEFTPADDING",  (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING",   (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 4),
        ("VALIGN",       (0, 0), (-1, -1), "TOP"),
    ]))
    return t


# ═══════════════════════════════════════════════════════════════════════════════
# PDF 1 — Clean printed batch record (single batch, normal data)
# ═══════════════════════════════════════════════════════════════════════════════
def create_pdf_1_clean_batch():
    path = os.path.join(OUT_PDF, "1_clean_batch_record.pdf")
    doc  = SimpleDocTemplate(path, pagesize=A4,
                             leftMargin=1.5*cm, rightMargin=1.5*cm,
                             topMargin=1.5*cm, bottomMargin=1.5*cm)
    W = A4[0] - 3*cm
    styles = getSampleStyleSheet()
    story  = []

    story.append(_make_header_table(
        "BATCH MANUFACTURING RECORD",
        "BMR-2025-0042", "Rev 3", "1 of 1"
    ))
    story.append(Spacer(1, 10))

    # Batch info section
    story.append(_section_bar("SECTION 1 — BATCH IDENTIFICATION", W))
    story.append(_info_row(
        [("Batch ID:", "BATCH-101"), ("Product Code:", "PROD-042")],
        [W * 0.15, W * 0.35, W * 0.15, W * 0.35]
    ))
    story.append(_info_row(
        [("Operator ID:", "OP-201"), ("Status:", "COMPLETED")],
        [W * 0.15, W * 0.35, W * 0.15, W * 0.35]
    ))
    story.append(_info_row(
        [("Batch Start:", "2025-03-10T08:00:00"), ("Batch End:", "2025-03-10T16:30:00")],
        [W * 0.15, W * 0.35, W * 0.15, W * 0.35]
    ))
    story.append(_info_row(
        [("Notes:", "Routine production batch. All parameters within spec.")],
        [W * 0.15, W * 0.85]
    ))
    story.append(Spacer(1, 10))

    # Parameters section
    story.append(_section_bar("SECTION 2 — IN-PROCESS PARAMETER MEASUREMENTS", W))
    story.append(Spacer(1, 4))

    param_header = ["Record ID", "Parameter", "Value", "Unit", "Recorded At", "Operator", "Status"]
    param_data = [
        ["REC-00101", "TEMPERATURE",  "22.3", "degC",  "2025-03-10T09:00:00", "OP-201", "PASS"],
        ["REC-00102", "PH",           "7.2",  "pH",    "2025-03-10T09:15:00", "OP-201", "PASS"],
        ["REC-00103", "PRESSURE",     "1.013","bar",   "2025-03-10T09:30:00", "OP-201", "PASS"],
        ["REC-00104", "TEMPERATURE",  "22.6", "degC",  "2025-03-10T10:00:00", "OP-201", "PASS"],
        ["REC-00105", "VISCOSITY",    "45.2", "mPas",  "2025-03-10T10:30:00", "OP-201", "PASS"],
        ["REC-00106", "PH",           "7.1",  "pH",    "2025-03-10T11:00:00", "OP-201", "PASS"],
        ["REC-00107", "TEMPERATURE",  "22.5", "degC",  "2025-03-10T11:30:00", "OP-201", "PASS"],
        ["REC-00108", "PRESSURE",     "1.015","bar",   "2025-03-10T12:00:00", "OP-201", "PASS"],
        ["REC-00109", "MOISTURE",     "3.1",  "%",     "2025-03-10T12:30:00", "OP-201", "PASS"],
        ["REC-00110", "VISCOSITY",    "44.8", "mPas",  "2025-03-10T13:00:00", "OP-201", "PASS"],
        ["REC-00111", "TEMPERATURE",  "22.4", "degC",  "2025-03-10T13:30:00", "OP-201", "PASS"],
        ["REC-00112", "PH",           "7.0",  "pH",    "2025-03-10T14:00:00", "OP-201", "PASS"],
    ]
    tdata = [param_header] + param_data
    col_w = [W*0.13, W*0.14, W*0.08, W*0.08, W*0.22, W*0.13, W*0.1]
    t = Table(tdata, colWidths=col_w, repeatRows=1)
    row_styles = [
        ("BACKGROUND",   (0, 0), (-1, 0),  C_NAVY),
        ("TEXTCOLOR",    (0, 0), (-1, 0),  C_WHITE),
        ("FONTNAME",     (0, 0), (-1, 0),  "Helvetica-Bold"),
        ("FONTSIZE",     (0, 0), (-1, -1), 7.5),
        ("GRID",         (0, 0), (-1, -1), 0.4, C_DGREY),
        ("LEFTPADDING",  (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING",   (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [C_WHITE, C_GREY]),
    ]
    # colour PASS green
    for i, row in enumerate(param_data, 1):
        if row[-1] == "PASS":
            t.setStyle(TableStyle([("TEXTCOLOR", (6, i), (6, i), C_GREEN)]))
    t.setStyle(TableStyle(row_styles))
    story.append(t)
    story.append(Spacer(1, 10))

    # Audit log section
    story.append(_section_bar("SECTION 3 — AUDIT LOG", W))
    story.append(Spacer(1, 4))
    log_header = ["Log ID", "Batch ID", "Operator", "Action", "Performed At", "Details"]
    log_data = [
        ["LOG-00101", "BATCH-101", "OP-201", "BATCH_START",     "2025-03-10T08:00:00", "Production run initiated"],
        ["LOG-00102", "BATCH-101", "OP-201", "PARAMETER_ENTRY", "2025-03-10T09:00:00", "Initial readings recorded"],
        ["LOG-00103", "BATCH-101", "OP-201", "MID_CHECK",       "2025-03-10T12:00:00", "Mid-process QC passed"],
        ["LOG-00104", "BATCH-101", "OP-201", "BATCH_COMPLETE",  "2025-03-10T16:30:00", "Batch closed. Released for QA review"],
    ]
    lt = Table([log_header] + log_data,
               colWidths=[W*0.12, W*0.12, W*0.1, W*0.16, W*0.22, W*0.28],
               repeatRows=1)
    lt.setStyle(TableStyle([
        ("BACKGROUND",   (0, 0), (-1, 0),  C_NAVY),
        ("TEXTCOLOR",    (0, 0), (-1, 0),  C_WHITE),
        ("FONTNAME",     (0, 0), (-1, 0),  "Helvetica-Bold"),
        ("FONTSIZE",     (0, 0), (-1, -1), 7.5),
        ("GRID",         (0, 0), (-1, -1), 0.4, C_DGREY),
        ("LEFTPADDING",  (0, 0), (-1, -1), 5),
        ("TOPPADDING",   (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [C_WHITE, C_GREY]),
    ]))
    story.append(lt)
    story.append(Spacer(1, 16))

    # Signature block
    story.append(_section_bar("SECTION 4 — SIGNATURES", W))
    sig_data = [
        ["Prepared By:", "J. Martinez", "Date:", "2025-03-10"],
        ["Reviewed By:", "S. Patel",    "Date:", "2025-03-11"],
        ["Approved By:", "K. Wong",     "Date:", "2025-03-11"],
    ]
    st = Table(sig_data, colWidths=[W*0.2, W*0.3, W*0.15, W*0.35])
    st.setStyle(TableStyle([
        ("FONTNAME",     (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME",     (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTSIZE",     (0, 0), (-1, -1), 8),
        ("GRID",         (0, 0), (-1, -1), 0.4, C_DGREY),
        ("BACKGROUND",   (0, 0), (-1, -1), C_GREY),
        ("LEFTPADDING",  (0, 0), (-1, -1), 6),
        ("TOPPADDING",   (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 6),
    ]))
    story.append(st)

    doc.build(story)
    print(f"  Created: {path}")


# ═══════════════════════════════════════════════════════════════════════════════
# PDF 2 — Multi-batch record with intentional violations planted
# ═══════════════════════════════════════════════════════════════════════════════
def create_pdf_2_multi_batch_with_issues():
    path = os.path.join(OUT_PDF, "2_multi_batch_with_violations.pdf")
    doc  = SimpleDocTemplate(path, pagesize=A4,
                             leftMargin=1.5*cm, rightMargin=1.5*cm,
                             topMargin=1.5*cm, bottomMargin=1.5*cm)
    W = A4[0] - 3*cm
    story = []

    story.append(_make_header_table(
        "QC LABORATORY BATCH RECORD",
        "QC-BMR-2025-0088", "Rev 1", "1 of 1"
    ))
    story.append(Spacer(1, 8))

    # Two batches
    batches = [
        {
            "batch_id": "BATCH-201",
            "product":  "PROD-088",
            "operator": "OP-305",
            "start":    "2025-05-20T07:30:00",
            "end":      "2025-05-20T15:00:00",
            "status":   "COMPLETED",
            "notes":    "Standard production run.",
        },
        {
            "batch_id": "BATCH-202",
            "product":  "PROD-088",
            "operator": "OP-307",
            "start":    "2025-05-21T08:00:00",
            "end":      "2025-05-21T14:00:00",
            "status":   "RELEASED",
            "notes":    "Minor temperature deviation at 10:15. Investigated — within acceptable range.",
        },
    ]

    for b in batches:
        story.append(_section_bar(f"BATCH RECORD — {b['batch_id']}", W))
        story.append(_info_row(
            [("Batch ID:", b["batch_id"]), ("Product Code:", b["product"])],
            [W*0.15, W*0.35, W*0.15, W*0.35]
        ))
        story.append(_info_row(
            [("Operator ID:", b["operator"]), ("Status:", b["status"])],
            [W*0.15, W*0.35, W*0.15, W*0.35]
        ))
        story.append(_info_row(
            [("Start:", b["start"]), ("End:", b["end"])],
            [W*0.15, W*0.35, W*0.15, W*0.35]
        ))
        story.append(_info_row(
            [("Notes:", b["notes"])],
            [W*0.15, W*0.85]
        ))
        story.append(Spacer(1, 6))

    story.append(Spacer(1, 4))
    story.append(_section_bar("IN-PROCESS MEASUREMENTS (Both Batches)", W))
    story.append(Spacer(1, 4))

    hdr = ["Record ID", "Batch ID", "Parameter", "Value", "Unit", "Recorded At", "Operator", "Status"]
    # BATCH-201 rows — clean
    rows_b201 = [
        ["REC-00201", "BATCH-201", "TEMPERATURE",  "23.1", "degC", "2025-05-20T08:00:00", "OP-305", "PASS"],
        ["REC-00202", "BATCH-201", "PH",           "6.9",  "pH",   "2025-05-20T09:00:00", "OP-305", "PASS"],
        ["REC-00203", "BATCH-201", "VISCOSITY",    "47.3", "mPas", "2025-05-20T10:00:00", "OP-305", "PASS"],
        ["REC-00204", "BATCH-201", "MOISTURE",     "2.8",  "%",    "2025-05-20T11:00:00", "OP-305", "PASS"],
        ["REC-00205", "BATCH-201", "PRESSURE",     "1.02", "bar",  "2025-05-20T12:00:00", "OP-305", "PASS"],
    ]
    # BATCH-202 rows — planted issues: duplicate REC-00206, missing value, out-of-range temp
    rows_b202 = [
        ["REC-00206", "BATCH-202", "TEMPERATURE",  "38.9", "degC", "2025-05-21T08:30:00", "OP-307", "FAIL"],  # out-of-range
        ["REC-00206", "BATCH-202", "PH",           "7.0",  "pH",   "2025-05-21T09:30:00", "OP-307", "PASS"],  # DUPLICATE record_id
        ["REC-00207", "BATCH-202", "VISCOSITY",    "",     "mPas", "2025-05-21T10:30:00", "OP-307", "PASS"],  # missing value
        ["REC-00208", "BATCH-202", "MOISTURE",     "3.2",  "%",    "2025-05-21T11:30:00", "OP-307", "PASS"],
        ["REC-00209", "BATCH-202", "PRESSURE",     "1.01", "bar",  "2025-05-21T12:30:00", "OP-307", "PASS"],
    ]

    tdata = [hdr] + rows_b201 + rows_b202
    col_w = [W*0.12, W*0.1, W*0.13, W*0.08, W*0.07, W*0.21, W*0.11, W*0.1]
    t = Table(tdata, colWidths=col_w, repeatRows=1)
    style = [
        ("BACKGROUND",   (0, 0), (-1, 0), C_NAVY),
        ("TEXTCOLOR",    (0, 0), (-1, 0), C_WHITE),
        ("FONTNAME",     (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",     (0, 0), (-1, -1), 7.5),
        ("GRID",         (0, 0), (-1, -1), 0.4, C_DGREY),
        ("LEFTPADDING",  (0, 0), (-1, -1), 5),
        ("TOPPADDING",   (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [C_WHITE, C_GREY]),
        # Highlight issues
        ("BACKGROUND",   (0, 6), (-1, 6), C_LRED),   # out-of-range row
        ("BACKGROUND",   (0, 7), (-1, 7), C_LRED),   # duplicate row
        ("BACKGROUND",   (3, 8), (3, 8), C_LRED),    # missing value cell
        ("TEXTCOLOR",    (7, 6), (7, 6), C_RED),
    ]
    t.setStyle(TableStyle(style))
    story.append(t)

    # Footer note
    story.append(Spacer(1, 12))
    note_style = ParagraphStyle("note", fontName="Helvetica-Oblique", fontSize=7.5,
                                textColor=C_DGREY)
    story.append(Paragraph(
        "* Highlighted rows contain data anomalies flagged for review. "
        "REC-00207 viscosity value missing — instrument malfunction at 10:30. "
        "REC-00206 temperature 38.9°C exceeds upper limit of 30.0°C. "
        "Duplicate record ID REC-00206 — data entry error corrected in LIMS.",
        note_style
    ))

    doc.build(story)
    print(f"  Created: {path}")


# ═══════════════════════════════════════════════════════════════════════════════
# PDF 3 — Audit log only (tests audit_logs table extraction)
# ═══════════════════════════════════════════════════════════════════════════════
def create_pdf_3_audit_log():
    path = os.path.join(OUT_PDF, "3_audit_log_report.pdf")
    doc  = SimpleDocTemplate(path, pagesize=A4,
                             leftMargin=1.5*cm, rightMargin=1.5*cm,
                             topMargin=1.5*cm, bottomMargin=1.5*cm)
    W = A4[0] - 3*cm
    story = []

    story.append(_make_header_table(
        "SYSTEM AUDIT TRAIL REPORT",
        "AUD-2025-0301", "Rev 2", "1 of 1"
    ))
    story.append(Spacer(1, 8))
    story.append(_section_bar("ELECTRONIC AUDIT TRAIL — 21 CFR PART 11 COMPLIANT", W))
    story.append(Spacer(1, 4))

    info_style = ParagraphStyle("info", fontName="Helvetica", fontSize=8, textColor=C_DGREY)
    story.append(Paragraph(
        "Report Period: 2025-06-01 to 2025-06-30 &nbsp;|&nbsp; "
        "System: BatchMaster v4.2 &nbsp;|&nbsp; Generated: 2025-07-01T09:00:00 &nbsp;|&nbsp; "
        "Generated By: SYSTEM",
        info_style
    ))
    story.append(Spacer(1, 8))

    hdr = ["Log ID", "Batch ID", "Operator", "Action", "Performed At", "Details"]
    actions = [
        ("LOG-00301", "BATCH-301", "OP-401", "BATCH_START",      "2025-06-02T07:00:00", "New batch initiated in BatchMaster"),
        ("LOG-00302", "BATCH-301", "OP-401", "PARAMETER_ENTRY",  "2025-06-02T09:00:00", "Temperature readings recorded"),
        ("LOG-00303", "BATCH-301", "OP-401", "DATA_CORRECTION",  "2025-06-02T10:22:00", "Corrected pH entry — original value 6.5 changed to 7.1"),
        ("LOG-00304", "BATCH-301", "OP-402", "SUPERVISOR_CHECK", "2025-06-02T11:00:00", "Mid-process review completed by supervisor"),
        ("LOG-00305", "BATCH-301", "OP-401", "PARAMETER_ENTRY",  "2025-06-02T13:00:00", "Afternoon readings recorded"),
        ("LOG-00306", "BATCH-301", "OP-402", "BATCH_COMPLETE",   "2025-06-02T15:30:00", "Batch closed. QA review initiated"),
        ("LOG-00307", "BATCH-302", "OP-403", "BATCH_START",      "2025-06-05T08:00:00", "Emergency batch — expedited protocol"),
        ("LOG-00308", "BATCH-302", "OP-403", "DEVIATION_REPORT", "2025-06-05T10:15:00", "DR-2025-042 opened — pressure spike at T+2h"),
        ("LOG-00309", "BATCH-302", "OP-403", "PARAMETER_ENTRY",  "2025-06-05T11:00:00", "Post-deviation readings within spec"),
        ("LOG-00310", "BATCH-302", "OP-402", "BATCH_COMPLETE",   "2025-06-05T14:00:00", "Batch completed. DR-2025-042 closed — no impact on product"),
        ("LOG-00311", "BATCH-303", "OP-401", "BATCH_START",      "2025-06-10T07:30:00", "Routine production"),
        ("LOG-00312", "BATCH-303", "OP-401", "PARAMETER_ENTRY",  "2025-06-10T09:30:00", "Morning readings OK"),
        ("LOG-00313", "BATCH-303", "OP-403", "BATCH_COMPLETE",   "2025-06-10T16:00:00", "Batch released for packaging"),
    ]
    tdata = [hdr] + list(actions)
    col_w = [W*0.11, W*0.1, W*0.09, W*0.17, W*0.2, W*0.33]
    t = Table(tdata, colWidths=col_w, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND",     (0, 0), (-1, 0),   C_NAVY),
        ("TEXTCOLOR",      (0, 0), (-1, 0),   C_WHITE),
        ("FONTNAME",       (0, 0), (-1, 0),   "Helvetica-Bold"),
        ("FONTSIZE",       (0, 0), (-1, -1),  7.5),
        ("GRID",           (0, 0), (-1, -1),  0.4, C_DGREY),
        ("LEFTPADDING",    (0, 0), (-1, -1),  5),
        ("TOPPADDING",     (0, 0), (-1, -1),  4),
        ("BOTTOMPADDING",  (0, 0), (-1, -1),  4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),  [C_WHITE, C_GREY]),
        # Highlight deviation & correction rows
        ("BACKGROUND",     (0, 3),  (-1, 3),  colors.HexColor("#fef9c3")),
        ("BACKGROUND",     (0, 8),  (-1, 8),  colors.HexColor("#fef9c3")),
    ]))
    story.append(t)

    doc.build(story)
    print(f"  Created: {path}")


# ═══════════════════════════════════════════════════════════════════════════════
# Image 1 — Handwritten-style batch record (PNG)
# ═══════════════════════════════════════════════════════════════════════════════
def create_image_1_handwritten():
    path = os.path.join(OUT_IMG, "1_handwritten_batch_record.png")

    W, H = 1200, 1600
    img = Image.new("RGB", (W, H), color=(250, 248, 240))
    d   = ImageDraw.Draw(img)

    def try_font(size, bold=False):
        try:
            name = "/System/Library/Fonts/Helvetica.ttc"
            return ImageFont.truetype(name, size)
        except Exception:
            return ImageFont.load_default()

    fnt_title  = try_font(28, bold=True)
    fnt_hdr    = try_font(18, bold=True)
    fnt_body   = try_font(16)
    fnt_small  = try_font(13)
    fnt_hand   = try_font(15)   # "handwritten" entries

    ink   = (20, 30, 80)
    hand  = (10, 40, 140)     # blue pen colour
    grey  = (140, 140, 140)
    red   = (180, 30, 30)
    green = (30, 120, 60)
    line  = (200, 195, 185)

    # ── Header box ─────────────────────────────────────────────────────────────
    d.rectangle([(30, 20), (W-30, 90)], fill=(26, 58, 92))
    d.text((W//2, 55), "PHARMACEUTICAL BATCH RECORD — HANDWRITTEN", font=fnt_hdr,
           fill=(255, 255, 255), anchor="mm")

    # ── Form border ────────────────────────────────────────────────────────────
    d.rectangle([(30, 100), (W-30, H-30)], outline=(100, 100, 130), width=2)

    # helper: ruled line
    def ruled(y): d.line([(50, y), (W-50, y)], fill=line, width=1)

    # ── Batch info section ─────────────────────────────────────────────────────
    y = 115
    d.text((50, y), "BATCH IDENTIFICATION", font=fnt_hdr, fill=ink)
    y += 30

    fields = [
        ("Batch ID:",        "BATCH-401",             50,  300),
        ("Product Code:",    "PROD-099",              630, 880),
        ("Operator ID:",     "OP-501",                50,  300),
        ("Date:",            "2025-08-15",            630, 880),
        ("Start Time:",      "07:45",                 50,  300),
        ("End Time:",        "15:30",                 630, 880),
        ("Status:",          "COMPLETED",             50,  300),
        ("Notes:",           "Routine batch. No deviations.", 630, 880),
    ]
    for i, (lbl, val, lx, vx) in enumerate(fields):
        row_y = y + i * 38
        ruled(row_y + 28)
        d.text((lx, row_y), lbl, font=fnt_body, fill=grey)
        d.text((vx, row_y), val, font=fnt_hand, fill=hand)

    y += len(fields) * 38 + 20

    # ── Divider ────────────────────────────────────────────────────────────────
    d.rectangle([(30, y), (W-30, y+36)], fill=(26, 58, 92))
    d.text((W//2, y+18), "IN-PROCESS MEASUREMENTS", font=fnt_hdr,
           fill=(255,255,255), anchor="mm")
    y += 50

    # column headers
    cols = [55, 180, 370, 490, 580, 810, 960, 1090]
    hdrs = ["Record ID", "Batch ID", "Parameter", "Value", "Unit", "Recorded At", "Operator", "Status"]
    for cx, hdr_txt in zip(cols, hdrs):
        d.text((cx, y), hdr_txt, font=fnt_small, fill=grey)
    y += 22
    ruled(y); y += 6

    # measurement rows
    params = [
        ("REC-00401", "BATCH-401", "TEMPERATURE", "22.8", "degC",  "2025-08-15T08:30:00", "OP-501", "PASS",  green),
        ("REC-00402", "BATCH-401", "PH",          "7.3",  "pH",    "2025-08-15T09:00:00", "OP-501", "PASS",  green),
        ("REC-00403", "BATCH-401", "PRESSURE",    "1.01", "bar",   "2025-08-15T09:30:00", "OP-501", "PASS",  green),
        ("REC-00404", "BATCH-401", "VISCOSITY",   "46.1", "mPas",  "2025-08-15T10:00:00", "OP-501", "PASS",  green),
        ("REC-00405", "BATCH-401", "MOISTURE",    "",     "%",     "2025-08-15T10:30:00", "OP-501", "PASS",  red),   # missing
        ("REC-00406", "BATCH-401", "TEMPERATURE", "22.5", "degC",  "2025-08-15T11:00:00", "OP-501", "PASS",  green),
        ("REC-00407", "BATCH-401", "PH",          "7.1",  "pH",    "2025-08-15T12:00:00", "OP-501", "PASS",  green),
        ("REC-00408", "BATCH-401", "TEMPERATURE", "23.0", "degC",  "2025-08-15T13:00:00", "OP-501", "PASS",  green),
        ("REC-00409", "BATCH-401", "VISCOSITY",   "45.7", "mPas",  "2025-08-15T14:00:00", "OP-501", "PASS",  green),
    ]
    for rec_id, bid, param, val, unit, ts, op, stat, stat_col in params:
        row_vals = [rec_id, bid, param, val, unit, ts, op, stat]
        for cx, rv in zip(cols, row_vals):
            col = stat_col if rv == stat else hand
            # Missing value shown as blank line
            if rv == "" and param == "MOISTURE":
                d.line([(cx, y+18), (cx+80, y+18)], fill=red, width=1)
            else:
                d.text((cx, y), rv, font=fnt_hand, fill=col)
        ruled(y + 26); y += 32

    # handwritten note
    y += 16
    d.text((55, y), "* REC-00405 moisture value not recorded — balance error at 10:30.", font=fnt_small, fill=red)
    y += 22
    d.text((55, y), "  Instrument recalibrated at 10:45. Repeat measurement taken at 14:30 (see REC-00410).", font=fnt_small, fill=ink)

    # ── Signatures ─────────────────────────────────────────────────────────────
    y = H - 160
    d.rectangle([(30, y), (W-30, y+130)], fill=(245, 245, 250), outline=(180,180,200))
    d.text((55, y+10), "SIGNATURES", font=fnt_hdr, fill=ink)
    d.text((55,  y+40), "Prepared By:  J. Martinez",   font=fnt_hand, fill=hand)
    d.text((55,  y+65), "Reviewed By:  S. Patel",      font=fnt_hand, fill=hand)
    d.text((600, y+40), "Date: 2025-08-15",             font=fnt_hand, fill=hand)
    d.text((600, y+65), "Date: 2025-08-16",             font=fnt_hand, fill=hand)
    d.text((55,  y+95), "Doc No: BMR-HAND-2025-001  |  Rev: 01  |  21 CFR Part 11 Compliant",
           font=fnt_small, fill=grey)

    img.save(path, dpi=(200, 200))
    print(f"  Created: {path}")


# ═══════════════════════════════════════════════════════════════════════════════
# Image 2 — Printed label / QC results sheet (JPG, slightly skewed)
# ═══════════════════════════════════════════════════════════════════════════════
def create_image_2_qc_sheet():
    path = os.path.join(OUT_IMG, "2_qc_results_sheet.jpg")

    W, H = 1100, 1400
    img = Image.new("RGB", (W, H), color=(255, 255, 255))
    d   = ImageDraw.Draw(img)

    def tf(size):
        try:
            return ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", size)
        except Exception:
            return ImageFont.load_default()

    fnt_t = tf(24)
    fnt_h = tf(16)
    fnt_b = tf(14)
    fnt_s = tf(11)

    navy  = (26, 58, 92)
    black = (20, 20, 20)
    grey  = (100, 100, 100)
    lgrey = (230, 235, 240)
    green_txt = (22, 101, 52)
    red_txt   = (185, 28, 28)

    # Header
    d.rectangle([(0, 0), (W, 70)], fill=navy)
    d.text((W//2, 35), "QC LABORATORY RESULTS SHEET", font=fnt_t,
           fill=(255,255,255), anchor="mm")

    # Meta
    y = 80
    meta = [
        ("Batch ID:",    "BATCH-501",              "Product:",   "PROD-055"),
        ("Operator:",    "OP-601",                 "Lab ID:",    "LAB-2025-0501"),
        ("Test Date:",   "2025-09-12",             "Status:",    "COMPLETED"),
        ("Start Time:",  "2025-09-12T06:00:00",    "End Time:",  "2025-09-12T13:00:00"),
    ]
    for lbl1, v1, lbl2, v2 in meta:
        d.rectangle([(20, y), (W-20, y+34)], fill=lgrey)
        d.text((30,   y+8), lbl1, font=fnt_h, fill=grey)
        d.text((200,  y+8), v1,   font=fnt_b, fill=black)
        d.text((580,  y+8), lbl2, font=fnt_h, fill=grey)
        d.text((730,  y+8), v2,   font=fnt_b, fill=black)
        y += 38

    y += 10
    d.rectangle([(20, y), (W-20, y+32)], fill=navy)
    d.text((30, y+7), "ANALYTICAL RESULTS", font=fnt_h, fill=(255,255,255))
    y += 36

    # Table header
    col_x = [25, 150, 310, 440, 530, 730, 880, 1010]
    headers = ["Record ID", "Batch", "Parameter", "Result", "Unit", "Timestamp", "Analyst", "Pass/Fail"]
    d.rectangle([(20, y), (W-20, y+28)], fill=(51, 65, 85))
    for cx, hh in zip(col_x, headers):
        d.text((cx, y+6), hh, font=fnt_s, fill=(200, 210, 230))
    y += 30

    rows = [
        ("REC-00501", "BATCH-501", "ASSAY",        "98.7",  "%",    "2025-09-12T07:00:00", "OP-601", "PASS",  green_txt),
        ("REC-00502", "BATCH-501", "WATER_CONTENT", "0.51",  "%",    "2025-09-12T07:30:00", "OP-601", "PASS",  green_txt),
        ("REC-00503", "BATCH-501", "PH",            "6.8",   "pH",   "2025-09-12T08:00:00", "OP-601", "PASS",  green_txt),
        ("REC-00504", "BATCH-501", "VISCOSITY",     "112.4", "mPas", "2025-09-12T08:30:00", "OP-601", "PASS",  green_txt),
        ("REC-00505", "BATCH-501", "PARTICLE_SIZE", "145.2", "nm",   "2025-09-12T09:00:00", "OP-601", "PASS",  green_txt),
        ("REC-00506", "BATCH-501", "TEMPERATURE",   "24.1",  "degC", "2025-09-12T09:30:00", "OP-601", "PASS",  green_txt),
        ("REC-00507", "BATCH-501", "ASSAY",         "97.9",  "%",    "2025-09-12T10:00:00", "OP-601", "PASS",  green_txt),
        ("REC-00508", "BATCH-501", "PH",            "6.7",   "pH",   "2025-09-12T10:30:00", "OP-601", "PASS",  green_txt),
        ("REC-00509", "BATCH-501", "WATER_CONTENT", "0.62",  "%",    "2025-09-12T11:00:00", "OP-601", "PASS",  green_txt),
        ("REC-00510", "BATCH-501", "PARTICLE_SIZE", "141.8", "nm",   "2025-09-12T11:30:00", "OP-601", "PASS",  green_txt),
    ]

    for i, row in enumerate(rows):
        bg = (255, 255, 255) if i % 2 == 0 else lgrey
        d.rectangle([(20, y), (W-20, y+27)], fill=bg)
        for cx, cell in zip(col_x, row[:-1]):  # skip color
            color = row[-1] if cell in ("PASS","FAIL") else black
            d.text((cx, y+6), str(cell), font=fnt_s, fill=color)
        d.rectangle([(20, y), (W-20, y+27)], outline=(200,200,210), width=1)
        y += 28

    # Summary box
    y += 16
    d.rectangle([(20, y), (W-20, y+80)], fill=(240, 253, 244), outline=(22, 101, 52), width=2)
    d.text((30, y+10), "SUMMARY",         font=fnt_h, fill=green_txt)
    d.text((30, y+32), "Total Tests: 10", font=fnt_b, fill=black)
    d.text((30, y+52), "Pass: 10   Fail: 0   Batch Disposition: RELEASED", font=fnt_b, fill=green_txt)

    # Signature
    y += 100
    d.text((30, y),    "Analyst Signature:  OP-601 / Dr. A. Singh",  font=fnt_b, fill=black)
    d.text((30, y+25), "QA Reviewed By:     OP-602 / K. Patel",     font=fnt_b, fill=black)
    d.text((30, y+50), "Date:               2025-09-12",             font=fnt_b, fill=black)
    d.text((30, y+78), "Form No: QC-LAB-2025-055  |  Rev: 02  |  Confidential", font=fnt_s, fill=grey)

    # slight grain for realism
    import random
    for _ in range(3000):
        x = random.randint(0, W-1)
        yy = random.randint(0, H-1)
        v = random.randint(0, 12)
        current = img.getpixel((x, yy))
        noisy = tuple(min(255, max(0, c + random.randint(-v, v))) for c in current)
        img.putpixel((x, yy), noisy)

    img.save(path, quality=88)
    print(f"  Created: {path}")


# ── Run all ───────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("Generating test PDFs...")
    create_pdf_1_clean_batch()
    create_pdf_2_multi_batch_with_issues()
    create_pdf_3_audit_log()

    print("Generating test images...")
    create_image_1_handwritten()
    create_image_2_qc_sheet()

    print("\nDone. Files saved to:")
    print(f"  PDFs:   tests/sample_pdfs/")
    print(f"  Images: tests/sample_images/")
    print("\nPlanted violations to look for:")
    print("  PDF 2: duplicate REC-00206, missing VISCOSITY value, TEMPERATURE=38.9 out-of-range")
    print("  IMG 1: missing MOISTURE value for REC-00405")

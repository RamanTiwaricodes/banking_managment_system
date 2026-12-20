"""PDF generation utilities for transaction receipts, statements, and admin reports."""

from io import BytesIO
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, HRFlowable
from config import Config

NAVY = colors.HexColor("#0B2545")
BLUE = colors.HexColor("#1D4E89")
LIGHT_BG = colors.HexColor("#F1F5F9")
ACCENT_GOLD = colors.HexColor("#D49B27")
BORDER = colors.HexColor("#CBD5E1")
SUCCESS = colors.HexColor("#0F766E")
DANGER = colors.HexColor("#B91C1C")
MUTED = colors.HexColor("#475569")


def _fmt_money(amount):
    return f"Rs. {float(amount):,.2f}"


def _fmt_type(ttype):
    return {
        "deposit": "Cash Deposit",
        "withdrawal": "Cash Withdrawal",
        "transfer_out": "Fund Transfer (Debit)",
        "transfer_in": "Fund Transfer (Credit)",
    }.get(ttype, ttype.replace("_", " ").title())


def _header_block(styles, doc_title, subtitle):
    """Build a standardized Navy-and-Gold ApexTrust Bank PDF header."""
    title_style = ParagraphStyle(
        "BankTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=19,
        textColor=colors.white,
        alignment=0,
        spaceAfter=2,
    )
    sub_style = ParagraphStyle(
        "BankSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.HexColor("#E2E8F0"),
        alignment=0,
    )
    right_style = ParagraphStyle(
        "DocRight",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=12,
        textColor=ACCENT_GOLD,
        alignment=2,
    )
    right_sub = ParagraphStyle(
        "DocRightSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        textColor=colors.HexColor("#CBD5E1"),
        alignment=2,
    )
    banner = Table(
        [
            [
                [Paragraph(Config.APP_NAME.upper(), title_style),
                 Paragraph(f"{Config.BANK_BRANCH}  |  IFSC: {Config.BANK_IFSC}", sub_style)],
                [Paragraph(doc_title.upper(), right_style),
                 Paragraph(subtitle, right_sub)],
            ]
        ],
        colWidths=[110 * mm, 70 * mm],
    )
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
        ("TOPPADDING", (0, 0), (-1, -1), 14),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
        ("LINEBELOW", (0, 0), (-1, -1), 3, ACCENT_GOLD),
    ]))
    return banner


def generate_transaction_receipt_pdf(txn: dict) -> BytesIO:
    """Create a polished single-page PDF receipt for one transaction."""
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=15 * mm, rightMargin=15 * mm,
        topMargin=15 * mm, bottomMargin=15 * mm,
        title=f"Receipt {txn['reference_id']}",
    )
    styles = getSampleStyleSheet()
    elements = [
        _header_block(styles, "Transaction Receipt", f"Generated: {datetime.now().strftime('%d %b %Y, %I:%M %p')}"),
        Spacer(1, 14),
    ]

    is_credit = txn["transaction_type"] in ("deposit", "transfer_in")
    amount_color = SUCCESS if is_credit else DANGER
    sign = "+" if is_credit else "-"

    summary = Table(
        [[
            Paragraph("<b>TRANSACTION STATUS</b><br/><font color='#0F766E' size='12'>COMPLETED</font>",
                      ParagraphStyle("s1", fontSize=9, leading=14, textColor=MUTED)),
            Paragraph(f"<b>TRANSACTION AMOUNT</b><br/><font color='{amount_color.hexval()}' size='16'><b>{sign} {_fmt_money(txn['amount'])}</b></font>",
                      ParagraphStyle("s2", fontSize=9, leading=18, alignment=2, textColor=MUTED)),
        ]],
        colWidths=[90 * mm, 90 * mm],
    )
    summary.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    elements.extend([summary, Spacer(1, 14)])

    rows = [
        ["Reference ID", txn["reference_id"]],
        ["Date & Time", txn["created_at"]],
        ["Transaction Type", _fmt_type(txn["transaction_type"])],
        ["Customer Name", f"{txn['full_name']} ({txn.get('customer_code', '')})"],
        ["Account Number", txn["account_number"]],
        ["Account Type", txn["account_type"]],
        ["Branch / IFSC", f"{txn.get('branch_code', Config.BRANCH_CODE)} / {txn.get('ifsc_code', Config.BANK_IFSC)}"],
    ]
    if txn.get("counterparty_account"):
        rows.append(["Counterparty Account", txn["counterparty_account"]])
    rows.extend([
        ["Description / Remarks", txn.get("description") or "-"],
        ["Amount", _fmt_money(txn["amount"])],
        ["Available Balance After", _fmt_money(txn["balance_after"])],
    ])

    detail_tbl = Table(rows, colWidths=[62 * mm, 118 * mm])
    detail_tbl.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("TEXTCOLOR", (0, 0), (0, -1), NAVY),
        ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#1E293B")),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    elements.extend([detail_tbl, Spacer(1, 20)])

    elements.append(HRFlowable(width="100%", thickness=0.75, color=BORDER))
    elements.append(Spacer(1, 8))
    note_style = ParagraphStyle("Note", fontSize=8, textColor=MUTED, leading=11)
    elements.append(Paragraph(
        "This is a computer-generated transaction receipt issued by ApexTrust Bank "
        "(Academic BCA Minor Project Demonstration) and does not require a physical signature. "
        "Please retain the Reference ID for future inquiries.",
        note_style,
    ))
    doc.build(elements)
    buf.seek(0)
    return buf


def generate_statement_pdf(title: str, subtitle: str, transactions: list, account_info: dict = None) -> BytesIO:
    """Create a formatted PDF account statement or admin transaction report."""
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=12 * mm, rightMargin=12 * mm,
        topMargin=14 * mm, bottomMargin=14 * mm,
        title=title,
    )
    styles = getSampleStyleSheet()
    elements = [
        _header_block(styles, title, subtitle),
        Spacer(1, 10),
    ]

    if account_info:
        info_tbl = Table(
            [
                ["Account Holder:", account_info["full_name"], "Account No:", account_info["account_number"]],
                ["Account Type:", account_info["account_type"], "IFSC Code:", account_info["ifsc_code"]],
                ["Status:", account_info["status"].title(), "Current Balance:", _fmt_money(account_info["balance"])],
            ],
            colWidths=[32 * mm, 62 * mm, 32 * mm, 60 * mm],
        )
        info_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
            ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("TEXTCOLOR", (0, 0), (0, -1), NAVY),
            ("TEXTCOLOR", (2, 0), (2, -1), NAVY),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        elements.extend([info_tbl, Spacer(1, 10)])

    total_in = sum(t["amount"] for t in transactions if t["transaction_type"] in ("deposit", "transfer_in"))
    total_out = sum(t["amount"] for t in transactions if t["transaction_type"] in ("withdrawal", "transfer_out"))

    kpi = Table(
        [[
            Paragraph(f"<b>Total Records</b><br/>{len(transactions)}", ParagraphStyle("k", fontSize=9, alignment=1, textColor=NAVY)),
            Paragraph(f"<b>Total Credits</b><br/><font color='#0F766E'>{_fmt_money(total_in)}</font>", ParagraphStyle("k2", fontSize=9, alignment=1, textColor=NAVY)),
            Paragraph(f"<b>Total Debits</b><br/><font color='#B91C1C'>{_fmt_money(total_out)}</font>", ParagraphStyle("k3", fontSize=9, alignment=1, textColor=NAVY)),
            Paragraph(f"<b>Net Flow</b><br/>{_fmt_money(total_in - total_out)}", ParagraphStyle("k4", fontSize=9, alignment=1, textColor=NAVY)),
        ]],
        colWidths=[46.5 * mm] * 4,
    )
    kpi.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EFF6FF")),
        ("BOX", (0, 0), (-1, -1), 0.6, BLUE),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    elements.extend([kpi, Spacer(1, 12)])

    header = ["Date", "Reference ID", "Account", "Type", "Description", "Amount", "Balance"]
    data = [header]
    cell_style = ParagraphStyle("cell", fontSize=7, leading=8.5, textColor=colors.HexColor("#1E293B"))

    if not transactions:
        data.append(["No transactions found for the selected criteria.", "", "", "", "", "", ""])
    else:
        for t in transactions:
            is_credit = t["transaction_type"] in ("deposit", "transfer_in")
            sign = "+" if is_credit else "-"
            short_type = {
                "deposit": "Deposit",
                "withdrawal": "Withdraw",
                "transfer_out": "Trf Out",
                "transfer_in": "Trf In",
            }.get(t["transaction_type"], t["transaction_type"])
            data.append([
                t["created_at"][:10],
                Paragraph(t["reference_id"], cell_style),
                t["account_number"],
                short_type,
                Paragraph((t.get("description") or "-")[:48], cell_style),
                f"{sign}{float(t['amount']):,.2f}",
                f"{float(t['balance_after']):,.2f}",
            ])

    tbl = Table(data, colWidths=[19 * mm, 32 * mm, 24 * mm, 16 * mm, 51 * mm, 22 * mm, 22 * mm], repeatRows=1)
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 7.5),
        ("FONTSIZE", (0, 1), (-1, -1), 7),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (5, 0), (6, -1), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    if not transactions:
        style_cmds.append(("SPAN", (0, 1), (-1, 1)))
        style_cmds.append(("ALIGN", (0, 1), (-1, 1), "CENTER"))
    tbl.setStyle(TableStyle(style_cmds))
    elements.append(tbl)

    elements.extend([
        Spacer(1, 14),
        Paragraph(
            f"Generated by {Config.APP_NAME} Banking Management System on {datetime.now().strftime('%d %b %Y, %I:%M %p')}. "
            "Amounts are expressed in INR (Rs.). All data is strictly for academic project demonstration.",
            ParagraphStyle("foot", fontSize=7.5, textColor=MUTED),
        ),
    ])

    doc.build(elements)
    buf.seek(0)
    return buf

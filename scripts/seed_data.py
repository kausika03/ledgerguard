"""
scripts/seed_data.py — Initializes SQLite ERP database and generates 6 realistic PDF invoices.

Generates:
  - data/erp.db: Normalized SQLite database with purchase orders and processed invoices.
  - sample_invoices/: 6 PDF invoices (3 clean, 3 tampered).
"""

import os
import sqlite3
from pathlib import Path
from typing import Optional
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    KeepTogether,
)

# Project paths
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DB_PATH = DATA_DIR / "erp.db"
SAMPLE_INVOICES_DIR = ROOT_DIR / "sample_invoices"


def init_database(db_path: Optional[Path] = None) -> None:
    """Creates tables in SQLite database."""
    target_db = db_path or DB_PATH
    target_db.parent.mkdir(parents=True, exist_ok=True)
    if target_db.exists():
        target_db.unlink()

    conn = sqlite3.connect(target_db)
    cursor = conn.cursor()

    # 1. purchase_orders
    cursor.execute("""
    CREATE TABLE purchase_orders (
        po_number TEXT PRIMARY KEY,
        vendor_name TEXT NOT NULL,
        vendor_gstin TEXT NOT NULL,
        issue_date TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('OPEN', 'PARTIALLY_FULFILLED', 'CLOSED')),
        total_taxable REAL NOT NULL,
        total_tax REAL NOT NULL,
        total_amount REAL NOT NULL
    );
    """)

    # 2. po_line_items
    cursor.execute("""
    CREATE TABLE po_line_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        po_number TEXT NOT NULL,
        item_description TEXT NOT NULL,
        hsn_code TEXT NOT NULL,
        quantity INTEGER NOT NULL,
        unit_price REAL NOT NULL,
        gst_rate REAL NOT NULL,
        taxable_amount REAL NOT NULL,
        total_amount REAL NOT NULL,
        FOREIGN KEY (po_number) REFERENCES purchase_orders (po_number)
    );
    """)

    # 3. processed_invoices
    cursor.execute("""
    CREATE TABLE processed_invoices (
        invoice_number TEXT PRIMARY KEY,
        po_number TEXT NOT NULL,
        vendor_gstin TEXT NOT NULL,
        invoice_date TEXT NOT NULL,
        total_amount REAL NOT NULL,
        reconciliation_status TEXT NOT NULL,
        findings_json TEXT,
        processed_at TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """)

    conn.commit()
    conn.close()
    print(f"[OK] Initialized SQLite database schema at: {target_db}")


def seed_purchase_orders(db_path: Optional[Path] = None) -> None:
    """Populates ERP database with 6 realistic Indian B2B Purchase Orders."""
    target_db = db_path or DB_PATH
    conn = sqlite3.connect(target_db)
    cursor = conn.cursor()

    po_records = [
        # PO-2026-01: IT Hardware (18% GST)
        {
            "po_number": "PO-2026-01",
            "vendor_name": "InfraTech Cloud Solutions Pvt Ltd",
            "vendor_gstin": "29AABCU9603R1ZM",
            "issue_date": "2026-01-10",
            "status": "OPEN",
            "items": [
                {
                    "item_description": "Dell Latitude 5440 Enterprise Laptop",
                    "hsn_code": "84713010",
                    "quantity": 10,
                    "unit_price": 65000.0,
                    "gst_rate": 18.0,
                },
                {
                    "item_description": "Dell 27-inch 4K USB-C Monitor",
                    "hsn_code": "85285200",
                    "quantity": 10,
                    "unit_price": 22000.0,
                    "gst_rate": 18.0,
                },
            ],
        },
        # PO-2026-02: Office Furniture (12% GST)
        {
            "po_number": "PO-2026-02",
            "vendor_name": "ErgoDesign Workspaces LLP",
            "vendor_gstin": "27AAACE8821B1ZL",
            "issue_date": "2026-01-12",
            "status": "OPEN",
            "items": [
                {
                    "item_description": "Ergonomic High-Back Mesh Chair",
                    "hsn_code": "94013000",
                    "quantity": 25,
                    "unit_price": 8500.0,
                    "gst_rate": 12.0,
                },
                {
                    "item_description": "Motorized Height Adjustable Desk (1400x700)",
                    "hsn_code": "94031000",
                    "quantity": 15,
                    "unit_price": 16500.0,
                    "gst_rate": 12.0,
                },
            ],
        },
        # PO-2026-03: Stationery & Paper (5% GST)
        {
            "po_number": "PO-2026-03",
            "vendor_name": "Apex Print & Paper Supplies",
            "vendor_gstin": "33AAHCA4192M1ZK",
            "issue_date": "2026-01-15",
            "status": "OPEN",
            "items": [
                {
                    "item_description": "A4 Multipurpose Copier Paper 75 GSM (Carton of 5 Reams)",
                    "hsn_code": "48025610",
                    "quantity": 50,
                    "unit_price": 1250.0,
                    "gst_rate": 5.0,
                },
                {
                    "item_description": "Thermal Receipt Paper Rolls 80mm (Pack of 50)",
                    "hsn_code": "48119090",
                    "quantity": 20,
                    "unit_price": 850.0,
                    "gst_rate": 5.0,
                },
            ],
        },
        # PO-2026-04: Network Infrastructure (18% GST)
        {
            "po_number": "PO-2026-04",
            "vendor_name": "Apex Logistics & Server Supplies",
            "vendor_gstin": "07AABCA1234D1ZE",
            "issue_date": "2026-01-18",
            "status": "OPEN",
            "items": [
                {
                    "item_description": "Cisco Catalyst 24-Port Gigabit Switch",
                    "hsn_code": "85176290",
                    "quantity": 4,
                    "unit_price": 32000.0,
                    "gst_rate": 18.0,
                },
                {
                    "item_description": "Cat6 UTP Patch Cable 3M (Pack of 10)",
                    "hsn_code": "85444990",
                    "quantity": 10,
                    "unit_price": 1500.0,
                    "gst_rate": 18.0,
                },
            ],
        },
        # PO-2026-05: Industrial Equipment (Contracted 12% GST)
        {
            "po_number": "PO-2026-05",
            "vendor_name": "Zenith Industrial Modular Solutions",
            "vendor_gstin": "29AAACZ6543N1Z1",
            "issue_date": "2026-01-20",
            "status": "OPEN",
            "items": [
                {
                    "item_description": "Heavy Duty Warehouse Storage Rack 6ft",
                    "hsn_code": "73089090",
                    "quantity": 8,
                    "unit_price": 14500.0,
                    "gst_rate": 12.0,
                },
                {
                    "item_description": "Hydraulic Hand Pallet Truck 2.5 Ton",
                    "hsn_code": "84279000",
                    "quantity": 2,
                    "unit_price": 21000.0,
                    "gst_rate": 12.0,
                },
            ],
        },
        # PO-2026-06: Security Hardware (18% GST)
        {
            "po_number": "PO-2026-06",
            "vendor_name": "CyberShield Security Hardware",
            "vendor_gstin": "27AABCC9988P1Z5",
            "issue_date": "2026-01-22",
            "status": "OPEN",
            "items": [
                {
                    "item_description": "Fortinet FortiGate 60F Firewall",
                    "hsn_code": "85176290",
                    "quantity": 2,
                    "unit_price": 48000.0,
                    "gst_rate": 18.0,
                },
                {
                    "item_description": "Rackmount Power Distribution Unit 8-Way",
                    "hsn_code": "85371000",
                    "quantity": 4,
                    "unit_price": 3500.0,
                    "gst_rate": 18.0,
                },
            ],
        },
    ]

    for po in po_records:
        total_taxable = 0.0
        total_tax = 0.0

        for item in po["items"]:
            taxable = round(item["quantity"] * item["unit_price"], 2)
            tax = round(taxable * (item["gst_rate"] / 100.0), 2)
            total = round(taxable + tax, 2)
            item["taxable_amount"] = taxable
            item["total_amount"] = total
            total_taxable += taxable
            total_tax += tax

        grand_total = round(total_taxable + total_tax, 2)

        cursor.execute(
            """
            INSERT INTO purchase_orders 
            (po_number, vendor_name, vendor_gstin, issue_date, status, total_taxable, total_tax, total_amount)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                po["po_number"],
                po["vendor_name"],
                po["vendor_gstin"],
                po["issue_date"],
                po["status"],
                total_taxable,
                total_tax,
                grand_total,
            ),
        )

        for item in po["items"]:
            cursor.execute(
                """
                INSERT INTO po_line_items 
                (po_number, item_description, hsn_code, quantity, unit_price, gst_rate, taxable_amount, total_amount)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    po["po_number"],
                    item["item_description"],
                    item["hsn_code"],
                    item["quantity"],
                    item["unit_price"],
                    item["gst_rate"],
                    item["taxable_amount"],
                    item["total_amount"],
                ),
            )

    # Seed an already processed record for duplicate test with INV-1006
    cursor.execute(
        """
        INSERT INTO processed_invoices 
        (invoice_number, po_number, vendor_gstin, invoice_date, total_amount, reconciliation_status, findings_json)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """,
        (
            "INV-1006",
            "PO-2026-06",
            "27AABCC9988P1Z5",
            "2026-01-25",
            129800.00,
            "APPROVED",
            '{"status": "Historical invoice paid in prior fiscal cycle"}',
        ),
    )

    conn.commit()
    conn.close()
    print(f"[OK] Seeded 6 Purchase Orders and 1 historical processed invoice into {target_db}")


def reset_erp_database(db_path: Optional[Path] = None) -> None:
    """Resets and re-seeds the SQLite ERP database cleanly."""
    init_database(db_path)
    seed_purchase_orders(db_path)


def create_invoice_pdf(
    file_path: Path,
    invoice_number: str,
    po_number: str,
    invoice_date: str,
    vendor_name: str,
    vendor_gstin: str,
    vendor_address: str,
    buyer_name: str,
    buyer_gstin: str,
    buyer_address: str,
    items: list,
) -> None:
    """Generates a professional Indian GST Tax Invoice PDF using reportlab."""
    doc = SimpleDocTemplate(
        str(file_path),
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=36,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "InvoiceTitle",
        parent=styles["Heading1"],
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#1e293b"),
        alignment=1,  # Center
    )
    bold_style = ParagraphStyle(
        "BoldText",
        parent=styles["Normal"],
        fontSize=9,
        leading=12,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#0f172a"),
    )
    regular_style = ParagraphStyle(
        "RegularText",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        fontName="Helvetica",
        textColor=colors.HexColor("#334155"),
    )
    table_header_style = ParagraphStyle(
        "TableHeader",
        parent=styles["Normal"],
        fontSize=8,
        leading=10,
        fontName="Helvetica-Bold",
        textColor=colors.white,
        alignment=1,
    )
    table_cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontSize=8,
        leading=10,
        fontName="Helvetica",
        textColor=colors.HexColor("#1e293b"),
    )
    table_cell_right = ParagraphStyle(
        "TableCellRight",
        parent=styles["Normal"],
        fontSize=8,
        leading=10,
        fontName="Helvetica",
        textColor=colors.HexColor("#1e293b"),
        alignment=2,  # Right
    )
    table_cell_right_bold = ParagraphStyle(
        "TableCellRightBold",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=10,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor("#0f172a"),
        alignment=2,  # Right
    )

    elements = []

    # 1. Header Banner
    elements.append(Paragraph("TAX INVOICE", title_style))
    elements.append(Spacer(1, 10))

    # 2. Metadata & Parties Table
    meta_data = [
        [
            Paragraph(f"<b>Seller / Vendor:</b><br/>{vendor_name}<br/>{vendor_address}<br/><b>GSTIN:</b> {vendor_gstin}", regular_style),
            Paragraph(
                f"<b>Invoice No:</b> {invoice_number}<br/>"
                f"<b>Invoice Date:</b> {invoice_date}<br/>"
                f"<b>PO Reference:</b> {po_number}<br/>"
                f"<b>Place of Supply:</b> Karnataka (29)",
                regular_style,
            ),
        ],
        [
            Paragraph(f"<b>Billed To (Buyer):</b><br/>{buyer_name}<br/>{buyer_address}<br/><b>GSTIN:</b> {buyer_gstin}", regular_style),
            Paragraph(
                f"<b>Payment Terms:</b> Net 30 Days<br/>"
                f"<b>Dispatch Mode:</b> Surface Courier<br/>"
                f"<b>Reverse Charge:</b> No",
                regular_style,
            ),
        ],
    ]
    meta_table = Table(meta_data, colWidths=[270, 270])
    meta_table.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#cbd5e1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ("PADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    elements.append(meta_table)
    elements.append(Spacer(1, 14))

    # 3. Line Items Table
    headers = [
        Paragraph("#", table_header_style),
        Paragraph("Description", table_header_style),
        Paragraph("HSN", table_header_style),
        Paragraph("Qty", table_header_style),
        Paragraph("Unit Price (₹)", table_header_style),
        Paragraph("Taxable (₹)", table_header_style),
        Paragraph("GST %", table_header_style),
        Paragraph("GST (₹)", table_header_style),
        Paragraph("Total (₹)", table_header_style),
    ]
    table_rows = [headers]

    subtotal = 0.0
    total_tax = 0.0

    for idx, item in enumerate(items, start=1):
        desc = item["description"]
        hsn = item["hsn"]
        qty = item["quantity"]
        rate = item["unit_price"]
        gst_pct = item["gst_rate"]
        taxable = round(qty * rate, 2)
        tax_amt = round(taxable * (gst_pct / 100.0), 2)
        total = round(taxable + tax_amt, 2)

        subtotal += taxable
        total_tax += tax_amt

        row = [
            Paragraph(str(idx), table_cell_style),
            Paragraph(desc, table_cell_style),
            Paragraph(hsn, table_cell_style),
            Paragraph(str(qty), table_cell_right),
            Paragraph(f"{rate:,.2f}", table_cell_right),
            Paragraph(f"{taxable:,.2f}", table_cell_right),
            Paragraph(f"{gst_pct:.1f}%", table_cell_right),
            Paragraph(f"{tax_amt:,.2f}", table_cell_right),
            Paragraph(f"{total:,.2f}", table_cell_right),
        ]
        table_rows.append(row)

    grand_total = round(subtotal + total_tax, 2)

    # Summary rows
    table_rows.append([
        Paragraph("", table_cell_style),
        Paragraph("<b>Subtotal (Taxable Amount)</b>", regular_style),
        Paragraph("", table_cell_style),
        Paragraph("", table_cell_style),
        Paragraph("", table_cell_style),
        Paragraph(f"₹{subtotal:,.2f}", table_cell_right_bold),
        Paragraph("", table_cell_style),
        Paragraph("", table_cell_style),
        Paragraph("", table_cell_style),
    ])
    table_rows.append([
        Paragraph("", table_cell_style),
        Paragraph("<b>Total Applicable GST (CGST+SGST / IGST)</b>", regular_style),
        Paragraph("", table_cell_style),
        Paragraph("", table_cell_style),
        Paragraph("", table_cell_style),
        Paragraph("", table_cell_style),
        Paragraph("", table_cell_style),
        Paragraph(f"₹{total_tax:,.2f}", table_cell_right_bold),
        Paragraph("", table_cell_style),
    ])
    table_rows.append([
        Paragraph("", table_cell_style),
        Paragraph("<b>GRAND TOTAL (Payable in INR)</b>", bold_style),
        Paragraph("", table_cell_style),
        Paragraph("", table_cell_style),
        Paragraph("", table_cell_style),
        Paragraph("", table_cell_style),
        Paragraph("", table_cell_style),
        Paragraph("", table_cell_style),
        Paragraph(f"<b>₹{grand_total:,.2f}</b>", table_cell_right_bold),
    ])

    col_widths = [20, 160, 48, 30, 62, 65, 40, 55, 60]
    items_table = Table(table_rows, colWidths=col_widths, repeatRows=1)
    items_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("GRID", (0, 0), (-1, -4), 0.5, colors.HexColor("#cbd5e1")),
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#94a3b8")),
        ("PADDING", (0, 0), (-1, -1), 4),
        ("BACKGROUND", (0, -3), (-1, -1), colors.HexColor("#f1f5f9")),
        ("LINEABOVE", (0, -3), (-1, -3), 1, colors.HexColor("#64748b")),
        ("LINEABOVE", (0, -1), (-1, -1), 1, colors.HexColor("#0f172a")),
    ]))
    elements.append(items_table)
    elements.append(Spacer(1, 15))

    # 4. Bank details & Signatory Footer
    footer_data = [
        [
            Paragraph(
                "<b>Bank Details for NEFT/RTGS:</b><br/>"
                "Bank: HDFC Bank Ltd | Branch: Koramangala 4th Block<br/>"
                "A/C No: 50200088991122 | IFSC: HDFC0000128<br/>"
                "<i>Computer-generated document. For inquiries contact accounts@vendor.com</i>",
                regular_style,
            ),
            Paragraph(
                f"<b>For {vendor_name}</b><br/><br/><br/>"
                "__________________________<br/>"
                "Authorized Signatory",
                ParagraphStyle("Sign", parent=regular_style, alignment=1),
            ),
        ]
    ]
    footer_table = Table(footer_data, colWidths=[340, 200])
    footer_table.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fafafa")),
        ("PADDING", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    elements.append(KeepTogether(footer_table))

    doc.build(elements)
    print(f"  -> Generated: {file_path.name}")


def generate_sample_invoices() -> None:
    """Generates the 6 required sample PDF invoices."""
    SAMPLE_INVOICES_DIR.mkdir(parents=True, exist_ok=True)

    buyer_name = "LedgerGuard Enterprises India Ltd"
    buyer_gstin = "29AAACL1234F1Z8"
    buyer_address = "Embassy TechVillage, Outer Ring Road, Bengaluru, KA - 560103"

    print(f"\n[INFO] Generating 6 sample invoices in {SAMPLE_INVOICES_DIR}...")

    # 1. INV-1001_clean.pdf (Exact match to PO-2026-01)
    create_invoice_pdf(
        file_path=SAMPLE_INVOICES_DIR / "INV-1001_clean.pdf",
        invoice_number="INV-1001",
        po_number="PO-2026-01",
        invoice_date="2026-01-22",
        vendor_name="InfraTech Cloud Solutions Pvt Ltd",
        vendor_gstin="29AABCU9603R1ZM",
        vendor_address="Indiranagar 100ft Road, Bengaluru, KA - 560038",
        buyer_name=buyer_name,
        buyer_gstin=buyer_gstin,
        buyer_address=buyer_address,
        items=[
            {
                "description": "Dell Latitude 5440 Enterprise Laptop",
                "hsn": "84713010",
                "quantity": 10,
                "unit_price": 65000.0,
                "gst_rate": 18.0,
            },
            {
                "description": "Dell 27-inch 4K USB-C Monitor",
                "hsn": "85285200",
                "quantity": 10,
                "unit_price": 22000.0,
                "gst_rate": 18.0,
            },
        ],
    )

    # 2. INV-1002_clean.pdf (Exact match to PO-2026-02)
    create_invoice_pdf(
        file_path=SAMPLE_INVOICES_DIR / "INV-1002_clean.pdf",
        invoice_number="INV-1002",
        po_number="PO-2026-02",
        invoice_date="2026-01-24",
        vendor_name="ErgoDesign Workspaces LLP",
        vendor_gstin="27AAACE8821B1ZL",
        vendor_address="MIDC Andheri East, Mumbai, MH - 400093",
        buyer_name=buyer_name,
        buyer_gstin=buyer_gstin,
        buyer_address=buyer_address,
        items=[
            {
                "description": "Ergonomic High-Back Mesh Chair",
                "hsn": "94013000",
                "quantity": 25,
                "unit_price": 8500.0,
                "gst_rate": 12.0,
            },
            {
                "description": "Motorized Height Adjustable Desk (1400x700)",
                "hsn": "94031000",
                "quantity": 15,
                "unit_price": 16500.0,
                "gst_rate": 12.0,
            },
        ],
    )

    # 3. INV-1003_clean.pdf (Exact match to PO-2026-03)
    create_invoice_pdf(
        file_path=SAMPLE_INVOICES_DIR / "INV-1003_clean.pdf",
        invoice_number="INV-1003",
        po_number="PO-2026-03",
        invoice_date="2026-01-25",
        vendor_name="Apex Print & Paper Supplies",
        vendor_gstin="33AAHCA4192M1ZK",
        vendor_address="Guindy Industrial Estate, Chennai, TN - 600032",
        buyer_name=buyer_name,
        buyer_gstin=buyer_gstin,
        buyer_address=buyer_address,
        items=[
            {
                "description": "A4 Multipurpose Copier Paper 75 GSM (Carton of 5 Reams)",
                "hsn": "48025610",
                "quantity": 50,
                "unit_price": 1250.0,
                "gst_rate": 5.0,
            },
            {
                "description": "Thermal Receipt Paper Rolls 80mm (Pack of 50)",
                "hsn": "48119090",
                "quantity": 20,
                "unit_price": 850.0,
                "gst_rate": 5.0,
            },
        ],
    )

    # 4. INV-1004_price_hike.pdf (Matches PO-2026-04, but item 2 inflated by ₹450/unit: 1500 -> 1950)
    create_invoice_pdf(
        file_path=SAMPLE_INVOICES_DIR / "INV-1004_price_hike.pdf",
        invoice_number="INV-1004",
        po_number="PO-2026-04",
        invoice_date="2026-01-26",
        vendor_name="Apex Logistics & Server Supplies",
        vendor_gstin="07AABCA1234D1ZE",
        vendor_address="Okhla Industrial Area Phase III, New Delhi, DL - 110020",
        buyer_name=buyer_name,
        buyer_gstin=buyer_gstin,
        buyer_address=buyer_address,
        items=[
            {
                "description": "Cisco Catalyst 24-Port Gigabit Switch",
                "hsn": "85176290",
                "quantity": 4,
                "unit_price": 32000.0,  # Matches PO
                "gst_rate": 18.0,
            },
            {
                "description": "Cat6 UTP Patch Cable 3M (Pack of 10)",
                "hsn": "85444990",
                "quantity": 10,
                "unit_price": 1950.0,  # INFLATED: Contracted is 1500.0 (drift = +450/unit)
                "gst_rate": 18.0,
            },
        ],
    )

    # 5. INV-1005_gst_mismatch.pdf (Matches PO-2026-05, but charges 18% GST instead of contracted 12%)
    create_invoice_pdf(
        file_path=SAMPLE_INVOICES_DIR / "INV-1005_gst_mismatch.pdf",
        invoice_number="INV-1005",
        po_number="PO-2026-05",
        invoice_date="2026-01-27",
        vendor_name="Zenith Industrial Modular Solutions",
        vendor_gstin="29AAACZ6543N1Z1",
        vendor_address="Peenya Industrial Area, Bengaluru, KA - 560058",
        buyer_name=buyer_name,
        buyer_gstin=buyer_gstin,
        buyer_address=buyer_address,
        items=[
            {
                "description": "Heavy Duty Warehouse Storage Rack 6ft",
                "hsn": "73089090",
                "quantity": 8,
                "unit_price": 14500.0,
                "gst_rate": 18.0,  # WRONG GST SLAB: Contracted is 12.0%
            },
            {
                "description": "Hydraulic Hand Pallet Truck 2.5 Ton",
                "hsn": "84279000",
                "quantity": 2,
                "unit_price": 21000.0,
                "gst_rate": 18.0,  # WRONG GST SLAB: Contracted is 12.0%
            },
        ],
    )

    # 6. INV-1006_phantom_item.pdf (Matches PO-2026-06, has phantom line item + duplicate invoice number)
    create_invoice_pdf(
        file_path=SAMPLE_INVOICES_DIR / "INV-1006_phantom_item.pdf",
        invoice_number="INV-1006",  # DUPLICATE: already exists in processed_invoices table
        po_number="PO-2026-06",
        invoice_date="2026-01-28",
        vendor_name="CyberShield Security Hardware",
        vendor_gstin="27AABCC9988P1Z5",
        vendor_address="Bandra-Kurla Complex (BKC), Mumbai, MH - 400051",
        buyer_name=buyer_name,
        buyer_gstin=buyer_gstin,
        buyer_address=buyer_address,
        items=[
            {
                "description": "Fortinet FortiGate 60F Firewall",
                "hsn": "85176290",
                "quantity": 2,
                "unit_price": 48000.0,
                "gst_rate": 18.0,
            },
            {
                "description": "Rackmount Power Distribution Unit 8-Way",
                "hsn": "85371000",
                "quantity": 4,
                "unit_price": 3500.0,
                "gst_rate": 18.0,
            },
            # PHANTOM UNAPPROVED ITEM:
            {
                "description": "Unscheduled Priority Express Delivery & Configuration Surcharge",
                "hsn": "996813",
                "quantity": 1,
                "unit_price": 12500.0,
                "gst_rate": 18.0,
            },
        ],
    )

    print("[OK] All 6 sample invoice PDFs generated successfully.")


def main() -> None:
    print("=" * 60)
    print("LedgerGuard Data Seeding & PDF Generation")
    print("=" * 60)
    init_database()
    seed_purchase_orders()
    generate_sample_invoices()
    print("=" * 60)
    print("Data Seeding Complete!")


if __name__ == "__main__":
    main()

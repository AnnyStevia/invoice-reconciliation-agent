"""Build a printable invoice from one benchmark record."""

from scripts.invoice_pdf.assignment import TWO_PAGE_PLANS, assignment_for
from scripts.invoice_pdf.errors import InvoiceGenerationError
from scripts.invoice_pdf.formatters import format_date
from scripts.invoice_pdf.stationery import ACCENTS, SUPPLIERS
from scripts.validate_benchmark import quantize_money

REQUIRED_FIELDS = (
    "benchmark_id",
    "supplier_invoice_number",
    "supplier_name",
    "purchase_order_id",
    "invoice_date",
    "currency",
    "vat_rate",
    "lines",
    "net_amount",
    "vat_amount",
    "gross_amount",
)

LINE_FIELDS = (
    "po_line_number",
    "sku",
    "description",
    "quantity",
    "unit_price",
    "net_amount",
    "vat_amount",
    "gross_amount",
)


def prepare_invoice(record):
    missing = [field for field in REQUIRED_FIELDS if field not in record]
    if missing:
        raise InvoiceGenerationError(
            f"{record.get('benchmark_id', '<unknown>')}: missing fields {missing}"
        )
    if not record["lines"]:
        raise InvoiceGenerationError(f"{record['benchmark_id']}: invoice has no lines")
    if record["supplier_name"] not in SUPPLIERS:
        raise InvoiceGenerationError(
            f"{record['benchmark_id']}: no letterhead for {record['supplier_name']}"
        )

    spec = assignment_for(record["benchmark_id"])
    lines = []
    seen = set()
    for source in record["lines"]:
        line_missing = [field for field in LINE_FIELDS if field not in source]
        if line_missing:
            raise InvoiceGenerationError(
                f"{record['benchmark_id']}: line missing fields {line_missing}"
            )
        po_line_number = int(source["po_line_number"])
        if po_line_number in seen:
            raise InvoiceGenerationError(
                f"{record['benchmark_id']}: repeated purchase-order line {po_line_number}"
            )
        seen.add(po_line_number)
        quantize_money(source["unit_price"])
        quantize_money(source["net_amount"])
        lines.append(
            {
                "po_line_number": po_line_number,
                "sku": source["sku"],
                "description": source["description"],
                "quantity": source["quantity"],
                "unit_price": source["unit_price"],
                "net_amount": source["net_amount"],
            }
        )

    plan = TWO_PAGE_PLANS.get(record["benchmark_id"])
    if spec["family"] == "E":
        _validate_page_plan(record["benchmark_id"], lines, plan)
    elif plan is not None:
        raise InvoiceGenerationError(f"{record['benchmark_id']}: unexpected two-page plan")

    if spec["family"] == "B" and record["supplier_name"] not in ACCENTS:
        raise InvoiceGenerationError(
            f"{record['benchmark_id']}: no header color for {record['supplier_name']}"
        )

    quantize_money(record["vat_rate"])
    quantize_money(record["net_amount"])
    quantize_money(record["vat_amount"])
    quantize_money(record["gross_amount"])

    return {
        "supplier_name": record["supplier_name"],
        "supplier_invoice_number": record["supplier_invoice_number"],
        "purchase_order_id": record["purchase_order_id"],
        "date_text": format_date(record["invoice_date"], spec["language"]),
        "currency": record["currency"],
        "vat_rate": record["vat_rate"],
        "net_amount": record["net_amount"],
        "vat_amount": record["vat_amount"],
        "gross_amount": record["gross_amount"],
        "language": spec["language"],
        "family": spec["family"],
        "lines": lines,
        "page_plan": plan,
    }


def _validate_page_plan(benchmark_id, lines, plan):
    if plan is None:
        raise InvoiceGenerationError(f"{benchmark_id}: missing two-page plan")
    numbers = [line["po_line_number"] for line in lines]
    covered = list(plan["page1"]) + list(plan["page2"])
    if covered != numbers:
        raise InvoiceGenerationError(
            f"{benchmark_id}: page plan {covered} does not follow purchase-order lines {numbers}"
        )
    if set(plan["page1"]) & set(plan["page2"]):
        raise InvoiceGenerationError(f"{benchmark_id}: a product row is assigned to both pages")

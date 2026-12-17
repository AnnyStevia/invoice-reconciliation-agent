import csv
import json
import re
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BENCHMARK_DIR = PROJECT_ROOT / "data" / "benchmark"
ERP_DIR = PROJECT_ROOT / "data" / "erp"

CENT = Decimal("0.01")
ROUNDING = ROUND_HALF_UP
UNKNOWN_SUPPLIER_NAME = "Sahara Import"
DUPLICATE_DOCUMENT = ("id", "SUP003", "fac-2026-0040")
_REPEATED_SPACES = re.compile(r"\s+")

EXPECTED_IDS = [f"INV-{index:03d}" for index in range(1, 31)]

INVOICE_FIELDS = (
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

FORBIDDEN_FIELDS = {
    "supplier_id",
    "goods_receipt_ids",
    "received_quantity",
    "ordered_quantity",
}

EXPECTED_DISTRIBUTION = {
    None: 20,
    "INCORRECT_UNIT_PRICE": 2,
    "INVOICE_QTY_EXCEEDS_ORDERED": 2,
    "MISSING_GOODS_RECEIPT": 1,
    "INVOICE_QTY_EXCEEDS_RECEIVED": 1,
    "DUPLICATE_INVOICE": 1,
    "INCORRECT_VAT": 1,
    "UNKNOWN_SUPPLIER": 1,
    "INCORRECT_CURRENCY": 1,
}

ANOMALY_PRIORITY = [
    "UNKNOWN_SUPPLIER",
    "DUPLICATE_INVOICE",
    "INVOICE_QTY_EXCEEDS_ORDERED",
    "MISSING_GOODS_RECEIPT",
    "INVOICE_QTY_EXCEEDS_RECEIVED",
    "INCORRECT_UNIT_PRICE",
    "INCORRECT_CURRENCY",
    "INCORRECT_VAT",
]


def load_csv(filename):
    file_path = ERP_DIR / filename
    with open(file_path, mode="r", newline="", encoding="utf-8") as csv_file:
        return list(csv.DictReader(csv_file))


def parse_benchmark_json(text):
    """Parse benchmark JSON without converting numbers to float."""

    return json.loads(text, parse_float=Decimal)


def load_json(path):
    with open(path, mode="r", encoding="utf-8") as json_file:
        return parse_benchmark_json(json_file.read())


def quantize_money(value):
    """Quantize a decimal amount to cents with half-up rounding."""

    if isinstance(value, float):
        raise TypeError("float is not valid for monetary values")
    if isinstance(value, Decimal):
        amount = value
    elif isinstance(value, int) and not isinstance(value, bool):
        amount = Decimal(value)
    elif isinstance(value, str):
        amount = Decimal(value)
    else:
        raise TypeError(f"unsupported monetary value: {value!r}")

    return amount.quantize(CENT, rounding=ROUNDING)


def dump_benchmark_json(value):
    """Serialize benchmark data with two-decimal JSON numbers."""

    return _encode(value, 0) + "\n"


def _encode(value, indent):
    spacer = " " * indent
    if isinstance(value, Decimal):
        return format(quantize_money(value), "f")
    if value is None:
        return "null"
    if isinstance(value, str):
        return json.dumps(value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, list):
        if not value:
            return "[]"
        inner = ",\n".join(
            f"{' ' * (indent + 2)}{_encode(item, indent + 2)}"
            for item in value
        )
        return "[\n" + inner + f"\n{spacer}]"
    if isinstance(value, dict):
        lines = [
            f"{' ' * (indent + 2)}{json.dumps(key)}: {_encode(item, indent + 2)}"
            for key, item in value.items()
        ]
        return "{\n" + ",\n".join(lines) + f"\n{spacer}}}"
    raise TypeError(type(value))


def normalize_supplier_name(name):
    """Trim, collapse whitespace, and case-fold a supplier name."""

    return _REPEATED_SPACES.sub(" ", str(name).strip()).casefold()


def normalize_invoice_number(number):
    """Trim and case-fold a supplier invoice number."""

    return str(number).strip().casefold()


def ensure_count(value):
    """Convert a quantity to Decimal. Floats are rejected first."""

    if isinstance(value, bool) or isinstance(value, float):
        raise TypeError("float is not valid for quantities")
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, Decimal):
        return value
    if isinstance(value, str):
        return Decimal(value)
    raise TypeError(f"unsupported quantity: {value!r}")


def is_accepted(primary_anomaly, supplier_po_mismatch):
    """ACCEPT requires no anomaly and a supplier that owns the purchase order."""

    return primary_anomaly is None and not supplier_po_mismatch


def select_primary_anomaly(detected):
    """Return the single highest-priority anomaly, or None."""

    for code in ANOMALY_PRIORITY:
        if code in detected:
            return code
    return None


def load_erp():
    suppliers = load_csv("suppliers.csv")
    purchase_orders = {
        (row["po_id"], int(row["line_no"])): row
        for row in load_csv("purchase_orders.csv")
    }
    receipts = defaultdict(list)
    for row in load_csv("goods_receipts.csv"):
        receipts[(row["po_id"], int(row["line_no"]))].append(row)

    by_normalized_name = {}
    for row in suppliers:
        normalized_name = normalize_supplier_name(row["name"])
        if normalized_name in by_normalized_name:
            raise ValueError(f"supplier names collide after normalization: {normalized_name}")
        by_normalized_name[normalized_name] = row

    return {
        "by_id": {row["supplier_id"]: row for row in suppliers},
        "by_name": {row["name"]: row for row in suppliers},
        "by_normalized_name": by_normalized_name,
        "orders": purchase_orders,
        "receipts": receipts,
    }


def resolve_supplier(erp, printed_name):
    """Resolve a printed name to a supplier row, or None when it is unknown."""

    return erp["by_normalized_name"].get(normalize_supplier_name(printed_name))


def document_key(invoice, erp):
    """Duplicate identity for a known supplier id, or a normalized unknown name."""

    invoice_number = normalize_invoice_number(invoice["supplier_invoice_number"])
    supplier = resolve_supplier(erp, invoice["supplier_name"])
    if supplier is None:
        return ("name", normalize_supplier_name(invoice["supplier_name"]), invoice_number)
    return ("id", supplier["supplier_id"], invoice_number)


def check_invoice_totals(invoice):
    """Return financial inconsistencies for one invoice."""

    errors = []
    benchmark_id = invoice.get("benchmark_id", "<missing id>")
    try:
        vat_rate = quantize_money(invoice["vat_rate"])
    except (TypeError, KeyError, ArithmeticError) as exc:
        return [f"{benchmark_id}: invalid vat_rate ({exc})"]

    line_nets = []
    line_vats = []
    line_grosses = []

    for line in invoice["lines"]:
        prefix = f"{benchmark_id} line {line.get('po_line_number', '?')}"
        try:
            net = quantize_money(ensure_count(line["quantity"]) * quantize_money(line["unit_price"]))
            vat = quantize_money(net * vat_rate)
            gross = quantize_money(net + vat)
        except (TypeError, KeyError, ArithmeticError) as exc:
            errors.append(f"{prefix}: cannot calculate amounts ({exc})")
            continue

        if quantize_money(line["net_amount"]) != net:
            errors.append(f"{prefix}: net_amount {line['net_amount']} != {net}")
        if quantize_money(line["vat_amount"]) != vat:
            errors.append(f"{prefix}: vat_amount {line['vat_amount']} != {vat}")
        if quantize_money(line["gross_amount"]) != gross:
            errors.append(f"{prefix}: gross_amount {line['gross_amount']} != {gross}")

        line_nets.append(net)
        line_vats.append(vat)
        line_grosses.append(gross)

    if len(line_nets) != len(invoice["lines"]):
        return errors

    net_total = quantize_money(sum(line_nets, Decimal("0")))
    vat_total = quantize_money(sum(line_vats, Decimal("0")))
    gross_total = quantize_money(sum(line_grosses, Decimal("0")))

    if quantize_money(invoice["net_amount"]) != net_total:
        errors.append(f"{benchmark_id}: net_amount does not equal the sum of lines")
    if quantize_money(invoice["vat_amount"]) != vat_total:
        errors.append(f"{benchmark_id}: vat_amount does not equal the sum of lines")
    if quantize_money(invoice["gross_amount"]) != gross_total:
        errors.append(f"{benchmark_id}: gross_amount does not equal the sum of lines")
    if quantize_money(invoice["vat_amount"]) != quantize_money(net_total * vat_rate):
        errors.append(f"{benchmark_id}: vat_amount does not equal net_amount × vat_rate")
    if quantize_money(invoice["gross_amount"]) != quantize_money(net_total + vat_total):
        errors.append(f"{benchmark_id}: gross_amount does not equal net_amount + vat_amount")

    return errors


def _detect_anomalies(invoice, erp, seen_documents):
    detected = set()
    supplier_po_mismatch = False
    supplier = resolve_supplier(erp, invoice["supplier_name"])

    if supplier is None:
        detected.add("UNKNOWN_SUPPLIER")

    identity = document_key(invoice, erp)
    if identity in seen_documents:
        detected.add("DUPLICATE_INVOICE")
    seen_documents.add(identity)

    po_currency = None
    for line in invoice["lines"]:
        quantity = ensure_count(line["quantity"])
        key = (invoice["purchase_order_id"], line["po_line_number"])
        order = erp["orders"].get(key)
        if order is None:
            continue

        if supplier is not None and order["supplier_id"] != supplier["supplier_id"]:
            supplier_po_mismatch = True

        po_currency = order["currency"]
        ordered_quantity = Decimal(int(order["qty_ordered"]))
        receipt_rows = erp["receipts"].get(key, [])
        received_quantity = Decimal(sum(int(row["qty_received"]) for row in receipt_rows))

        if quantity > ordered_quantity:
            detected.add("INVOICE_QTY_EXCEEDS_ORDERED")
        if not receipt_rows:
            detected.add("MISSING_GOODS_RECEIPT")
        elif quantity > received_quantity:
            detected.add("INVOICE_QTY_EXCEEDS_RECEIVED")
        if quantize_money(line["unit_price"]) != quantize_money(order["unit_price"]):
            detected.add("INCORRECT_UNIT_PRICE")

    if po_currency is not None and invoice["currency"] != po_currency:
        detected.add("INCORRECT_CURRENCY")

    if supplier is not None and quantize_money(invoice["vat_rate"]) != quantize_money(supplier["vat_rate"]):
        detected.add("INCORRECT_VAT")

    return detected, supplier_po_mismatch


def classify_invoices(invoices, erp=None):
    """Classify each invoice. The first matching priority rule wins."""

    erp = load_erp() if erp is None else erp
    seen_documents = set()
    anomalies = {}
    supplier_po_mismatches = {}

    for invoice in sorted(invoices, key=lambda item: item["benchmark_id"]):
        detected, supplier_po_mismatch = _detect_anomalies(invoice, erp, seen_documents)
        benchmark_id = invoice["benchmark_id"]
        anomalies[benchmark_id] = select_primary_anomaly(detected)
        supplier_po_mismatches[benchmark_id] = supplier_po_mismatch

    return anomalies, supplier_po_mismatches


def _invoice_content(invoice):
    return {
        key: value
        for key, value in invoice.items()
        if key != "benchmark_id"
    }


def _schema_errors(invoice):
    errors = []
    benchmark_id = invoice.get("benchmark_id", "<missing id>")
    forbidden = FORBIDDEN_FIELDS.intersection(invoice)
    if forbidden:
        errors.append(f"{benchmark_id}: ERP-only fields on invoice {sorted(forbidden)}")

    missing = [field for field in INVOICE_FIELDS if field not in invoice]
    if missing:
        errors.append(f"{benchmark_id}: missing invoice fields {missing}")
        return errors

    if not str(invoice["supplier_name"]).strip():
        errors.append(f"{benchmark_id}: supplier_name is empty")

    for line in invoice["lines"]:
        line_forbidden = FORBIDDEN_FIELDS.intersection(line)
        if line_forbidden:
            errors.append(
                f"{benchmark_id}: ERP-only fields on line {sorted(line_forbidden)}"
            )
        line_missing = [field for field in LINE_FIELDS if field not in line]
        if line_missing:
            errors.append(
                f"{benchmark_id} line {line.get('po_line_number', '?')}: "
                f"missing fields {line_missing}"
            )

    return errors


def validate_records(invoices, expected_results):
    """Validate invoice source data against the ERP and the expected results."""

    errors = []

    if not isinstance(invoices, list) or len(invoices) != 30:
        return [
            "Expected 30 invoices, found "
            f"{len(invoices) if isinstance(invoices, list) else type(invoices).__name__}"
        ]

    if not isinstance(expected_results, list) or len(expected_results) != 30:
        return [
            "Expected 30 expected results, found "
            f"{len(expected_results) if isinstance(expected_results, list) else type(expected_results).__name__}"
        ]

    invoice_ids = [invoice.get("benchmark_id") for invoice in invoices]
    expected_ids = [result.get("benchmark_id") for result in expected_results]

    if invoice_ids != EXPECTED_IDS:
        errors.append(f"Invoice benchmark IDs are {invoice_ids}")
    if expected_ids != EXPECTED_IDS:
        errors.append(f"Expected-result benchmark IDs are {expected_ids}")
    if invoice_ids != expected_ids:
        errors.append("Benchmark IDs differ between invoices and expected results")

    for invoice in invoices:
        errors.extend(_schema_errors(invoice))

    if any(invoice.get("benchmark_id") == "<missing id>" or "lines" not in invoice or "supplier_name" not in invoice for invoice in invoices):
        return errors

    erp = load_erp()
    results_by_id = {result["benchmark_id"]: result for result in expected_results}
    invoices_by_id = {invoice["benchmark_id"]: invoice for invoice in invoices}
    classified, supplier_po_mismatches = classify_invoices(invoices, erp)

    for invoice in invoices:
        benchmark_id = invoice["benchmark_id"]
        result = results_by_id[benchmark_id]
        anomaly = result["primary_anomaly"]
        errors.extend(check_invoice_totals(invoice))

        if classified[benchmark_id] != anomaly:
            errors.append(
                f"{benchmark_id}: classified {classified[benchmark_id]} != approved {anomaly}"
            )

        if result["expected_status"] != ("REJECT" if anomaly else "ACCEPT"):
            errors.append(f"{benchmark_id}: status does not match primary_anomaly")

        if not isinstance(result["secondary_observations"], list):
            errors.append(f"{benchmark_id}: secondary_observations must be a list")

        if supplier_po_mismatches[benchmark_id]:
            errors.append(
                f"{benchmark_id}: resolved supplier does not own the purchase order"
            )

        for line in invoice["lines"]:
            order = erp["orders"].get((invoice["purchase_order_id"], line["po_line_number"]))
            if order is None:
                errors.append(
                    f"{benchmark_id}: unknown PO line "
                    f"{invoice['purchase_order_id']}/{line['po_line_number']}"
                )
                continue
            if line["sku"] != order["sku"]:
                errors.append(f"{benchmark_id}: SKU {line['sku']} != {order['sku']}")
            if line["description"] != order["description"]:
                errors.append(f"{benchmark_id}: description does not match the PO line")

    original = invoices_by_id.get("INV-001")
    duplicate = invoices_by_id.get("INV-021")
    duplicate_result = results_by_id.get("INV-021")

    if original and duplicate:
        if document_key(original, erp) != document_key(duplicate, erp):
            errors.append("INV-001 and INV-021 must share supplier identity and invoice number")
        if document_key(original, erp) != DUPLICATE_DOCUMENT:
            errors.append(f"Duplicate document key is {document_key(original, erp)}")
        if _invoice_content(original) != _invoice_content(duplicate):
            errors.append("INV-021 is not an exact content duplicate of INV-001")
    if duplicate_result is not None:
        if duplicate_result.get("duplicate_of") != "INV-001":
            errors.append("INV-021 duplicate_of must be INV-001")
        if duplicate_result.get("primary_anomaly") != "DUPLICATE_INVOICE":
            errors.append("INV-021 primary anomaly must be DUPLICATE_INVOICE")

    for result in expected_results:
        if result["benchmark_id"] != "INV-021" and result.get("duplicate_of") is not None:
            errors.append(f"{result['benchmark_id']}: duplicate_of must be null")

    owners = defaultdict(list)
    for invoice in sorted(invoices, key=lambda item: item["benchmark_id"]):
        if "supplier_name" in invoice and "supplier_invoice_number" in invoice:
            owners[document_key(invoice, erp)].append(invoice["benchmark_id"])

    for key, ids in owners.items():
        if key == DUPLICATE_DOCUMENT:
            if ids != ["INV-001", "INV-021"]:
                errors.append(f"Duplicate document owners are {ids}")
        elif len(ids) != 1:
            errors.append(f"Supplier document {key} is duplicated by {ids}")

    distribution = defaultdict(int)
    for result in expected_results:
        distribution[result["primary_anomaly"]] += 1

    if dict(distribution) != EXPECTED_DISTRIBUTION:
        errors.append(f"Anomaly distribution is {dict(distribution)}")

    return errors


def validate_benchmark(
    invoices_path=BENCHMARK_DIR / "invoices.json",
    expected_path=BENCHMARK_DIR / "expected_results.json",
):
    """Validate the benchmark files. Return a list of error strings."""

    try:
        invoices = load_json(invoices_path)
    except (OSError, json.JSONDecodeError) as exc:
        return [f"Cannot parse {invoices_path.name}: {exc}"]

    try:
        expected_results = load_json(expected_path)
    except (OSError, json.JSONDecodeError) as exc:
        return [f"Cannot parse {expected_path.name}: {exc}"]

    return validate_records(invoices, expected_results)


def main():
    errors = validate_benchmark()

    if errors:
        print("BENCHMARK VALIDATION FAILED")
        for error in errors:
            print(f"- {error}")
        raise SystemExit(1)

    print("BENCHMARK VALIDATION PASSED")
    print("30 invoices and 30 expected results match the approved specification.")


if __name__ == "__main__":
    main()

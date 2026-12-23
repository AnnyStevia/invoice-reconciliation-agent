import copy
from decimal import Decimal

import pytest

from scripts.validate_benchmark import (
    BENCHMARK_DIR,
    EXPECTED_DISTRIBUTION,
    UNKNOWN_SUPPLIER_NAME,
    check_invoice_totals,
    classify_invoices,
    document_key,
    is_accepted,
    load_erp,
    load_json,
    parse_benchmark_json,
    quantize_money,
    select_primary_anomaly,
    validate_benchmark,
    validate_records,
)

APPROVED_SCENARIOS = [
    ("INV-001", "9000.00", "1800.00", "10800.00", "0.20", None),
    ("INV-002", "55560.00", "11112.00", "66672.00", "0.20", None),
    ("INV-003", "34320.00", "6864.00", "41184.00", "0.20", None),
    ("INV-004", "13400.00", "2680.00", "16080.00", "0.20", None),
    ("INV-005", "45400.00", "9080.00", "54480.00", "0.20", None),
    ("INV-006", "49660.00", "9932.00", "59592.00", "0.20", None),
    ("INV-007", "41320.00", "8264.00", "49584.00", "0.20", None),
    ("INV-008", "5960.00", "1192.00", "7152.00", "0.20", None),
    ("INV-009", "7800.00", "1560.00", "9360.00", "0.20", None),
    ("INV-010", "37500.00", "7500.00", "45000.00", "0.20", None),
    ("INV-011", "14400.00", "2880.00", "17280.00", "0.20", None),
    ("INV-012", "26160.00", "5232.00", "31392.00", "0.20", None),
    ("INV-013", "67600.00", "13520.00", "81120.00", "0.20", None),
    ("INV-014", "7500.00", "1500.00", "9000.00", "0.20", None),
    ("INV-015", "42500.00", "8500.00", "51000.00", "0.20", None),
    ("INV-016", "2160.00", "432.00", "2592.00", "0.20", None),
    ("INV-017", "121500.00", "24300.00", "145800.00", "0.20", None),
    ("INV-018", "21600.00", "4320.00", "25920.00", "0.20", None),
    ("INV-019", "1500.00", "300.00", "1800.00", "0.20", None),
    ("INV-020", "61800.00", "12360.00", "74160.00", "0.20", None),
    ("INV-021", "9000.00", "1800.00", "10800.00", "0.20", "DUPLICATE_INVOICE"),
    ("INV-022", "21450.00", "4290.00", "25740.00", "0.20", "INCORRECT_UNIT_PRICE"),
    ("INV-023", "10500.00", "2100.00", "12600.00", "0.20", "INCORRECT_UNIT_PRICE"),
    ("INV-024", "6000.00", "1200.00", "7200.00", "0.20", "INVOICE_QTY_EXCEEDS_ORDERED"),
    ("INV-025", "4500.00", "900.00", "5400.00", "0.20", "INVOICE_QTY_EXCEEDS_ORDERED"),
    ("INV-026", "20400.00", "4080.00", "24480.00", "0.20", "MISSING_GOODS_RECEIPT"),
    ("INV-027", "1500.00", "300.00", "1800.00", "0.20", "INVOICE_QTY_EXCEEDS_RECEIVED"),
    ("INV-028", "2800.00", "196.00", "2996.00", "0.07", "INCORRECT_VAT"),
    ("INV-029", "1000.00", "200.00", "1200.00", "0.20", "UNKNOWN_SUPPLIER"),
    ("INV-030", "700.00", "140.00", "840.00", "0.20", "INCORRECT_CURRENCY"),
]

FORBIDDEN_FIELDS = {"supplier_id", "goods_receipt_ids", "received_quantity"}


def _load_benchmark():
    invoices = load_json(BENCHMARK_DIR / "invoices.json")
    expected = load_json(BENCHMARK_DIR / "expected_results.json")
    return invoices, expected


def test_benchmark_files_match_the_approved_specification():
    errors = validate_benchmark()

    assert errors == []


def test_anomaly_distribution_covers_thirty_invoices():
    assert sum(EXPECTED_DISTRIBUTION.values()) == 30
    assert EXPECTED_DISTRIBUTION[None] == 20
    assert EXPECTED_DISTRIBUTION["MISSING_GOODS_RECEIPT"] == 1
    assert EXPECTED_DISTRIBUTION["INVOICE_QTY_EXCEEDS_RECEIVED"] == 1


def test_financial_check_flags_a_mismatched_line_total():
    invoice = {
        "benchmark_id": "INV-TEST",
        "vat_rate": Decimal("0.20"),
        "lines": [
            {
                "po_line_number": 1,
                "quantity": 2,
                "unit_price": Decimal("10.00"),
                "net_amount": Decimal("20.00"),
                "vat_amount": Decimal("4.00"),
                "gross_amount": Decimal("99.00"),
            }
        ],
        "net_amount": Decimal("20.00"),
        "vat_amount": Decimal("4.00"),
        "gross_amount": Decimal("24.00"),
    }

    errors = check_invoice_totals(invoice)

    assert any("gross_amount" in error for error in errors)


def test_invoice_source_has_no_erp_only_fields():
    invoices, _expected = _load_benchmark()

    for invoice in invoices:
        assert FORBIDDEN_FIELDS.isdisjoint(invoice)
        assert invoice["supplier_name"].strip()
        for line in invoice["lines"]:
            assert FORBIDDEN_FIELDS.isdisjoint(line)
            assert "po_line_number" in line
            assert "sku" in line
            assert "quantity" in line
            assert "unit_price" in line


def test_supplier_names_come_from_the_erp_except_the_unknown_supplier():
    invoices, _expected = _load_benchmark()
    erp = load_erp()
    unknown = next(invoice for invoice in invoices if invoice["benchmark_id"] == "INV-029")

    assert unknown["supplier_name"] == UNKNOWN_SUPPLIER_NAME
    assert unknown["supplier_name"] not in erp["by_name"]

    for invoice in invoices:
        if invoice["benchmark_id"] == "INV-029":
            continue
        order = erp["orders"][(invoice["purchase_order_id"], invoice["lines"][0]["po_line_number"])]
        assert invoice["supplier_name"] == erp["by_id"][order["supplier_id"]]["name"]


def test_duplicate_detection_uses_supplier_identity_and_invoice_number():
    invoices, expected = _load_benchmark()
    erp = load_erp()
    original = invoices[0]
    duplicate = invoices[20]

    assert document_key(original, erp) == ("id", "SUP003", "fac-2026-0040")
    assert document_key(duplicate, erp) == document_key(original, erp)
    assert expected[20]["duplicate_of"] == "INV-001"
    assert expected[20]["primary_anomaly"] == "DUPLICATE_INVOICE"

    keys = [document_key(invoice, erp) for invoice in invoices]
    assert keys.count(document_key(original, erp)) == 2
    assert all(keys.count(key) == 1 for key in keys if key != document_key(original, erp))


def test_classifier_matches_approved_anomaly_labels():
    invoices, expected = _load_benchmark()
    classified, mismatches = classify_invoices(invoices)

    assert classified["INV-024"] == "INVOICE_QTY_EXCEEDS_ORDERED"
    assert classified["INV-026"] == "MISSING_GOODS_RECEIPT"
    assert classified["INV-027"] == "INVOICE_QTY_EXCEEDS_RECEIVED"
    assert classified["INV-021"] == "DUPLICATE_INVOICE"
    assert classified["INV-029"] == "UNKNOWN_SUPPLIER"
    assert not any(mismatches.values())

    for result in expected:
        assert classified[result["benchmark_id"]] == result["primary_anomaly"]


def test_anomaly_priority_is_deterministic():
    assert select_primary_anomaly({
        "INVOICE_QTY_EXCEEDS_RECEIVED",
        "INCORRECT_UNIT_PRICE",
        "INVOICE_QTY_EXCEEDS_ORDERED",
    }) == "INVOICE_QTY_EXCEEDS_ORDERED"
    assert select_primary_anomaly({
        "INVOICE_QTY_EXCEEDS_RECEIVED",
        "MISSING_GOODS_RECEIPT",
    }) == "MISSING_GOODS_RECEIPT"
    assert select_primary_anomaly({
        "UNKNOWN_SUPPLIER",
        "DUPLICATE_INVOICE",
        "INCORRECT_CURRENCY",
    }) == "UNKNOWN_SUPPLIER"
    assert select_primary_anomaly(set()) is None


def test_money_parses_as_decimal_and_rounds_half_up():
    parsed = parse_benchmark_json('{"vat_rate": 0.07, "amount": 196.00}')

    assert parsed["vat_rate"] == Decimal("0.07")
    assert type(parsed["amount"]) is Decimal
    assert quantize_money(Decimal("1.225")) == Decimal("1.23")
    assert quantize_money(Decimal("1.005")) == Decimal("1.01")
    assert quantize_money(parsed["amount"]) == Decimal("196.00")


def test_invalid_benchmark_records_are_rejected():
    invoices, expected = _load_benchmark()

    with_receipt = copy.deepcopy(invoices)
    with_receipt[0]["lines"][0]["goods_receipt_ids"] = ["GR071"]
    assert validate_records(with_receipt, expected)

    missing_name = copy.deepcopy(invoices)
    del missing_name[0]["supplier_name"]
    assert validate_records(missing_name, expected)

    wrong_total = copy.deepcopy(invoices)
    wrong_total[0]["net_amount"] = Decimal("1.00")
    assert any("net_amount" in error for error in validate_records(wrong_total, expected))


def test_approved_scenarios_and_amounts_are_unchanged():
    invoices, expected = _load_benchmark()

    assert len(invoices) == 30
    assert len(expected) == 30

    for invoice, result, approved in zip(invoices, expected, APPROVED_SCENARIOS):
        benchmark_id, net, vat, gross, vat_rate, anomaly = approved
        assert invoice["benchmark_id"] == benchmark_id
        assert result["benchmark_id"] == benchmark_id
        assert quantize_money(invoice["net_amount"]) == Decimal(net)
        assert quantize_money(invoice["vat_amount"]) == Decimal(vat)
        assert quantize_money(invoice["gross_amount"]) == Decimal(gross)
        assert quantize_money(invoice["vat_rate"]) == Decimal(vat_rate)
        assert result["primary_anomaly"] == anomaly
        assert result["expected_status"] == ("REJECT" if anomaly else "ACCEPT")


def _invoice(invoices, benchmark_id):
    return next(invoice for invoice in invoices if invoice["benchmark_id"] == benchmark_id)


def test_known_supplier_on_another_purchase_order_is_not_accepted():
    invoices, _expected = _load_benchmark()
    wrong_supplier = copy.deepcopy(_invoice(invoices, "INV-016"))
    wrong_supplier["benchmark_id"] = "INV-901"
    wrong_supplier["supplier_name"] = "Euro Supplies"
    wrong_supplier["supplier_invoice_number"] = "FAC-TEST-901"

    classified, mismatches = classify_invoices([wrong_supplier])

    assert classified["INV-901"] != "UNKNOWN_SUPPLIER"
    assert classified["INV-901"] is None
    assert mismatches["INV-901"] is True
    assert is_accepted(classified["INV-901"], mismatches["INV-901"]) is False


def test_genuinely_unknown_supplier_is_classified_unknown():
    invoices, _expected = _load_benchmark()
    unknown = copy.deepcopy(_invoice(invoices, "INV-016"))
    unknown["benchmark_id"] = "INV-902"
    unknown["supplier_name"] = "No Such Trading"
    unknown["supplier_invoice_number"] = "FAC-TEST-902"

    classified, mismatches = classify_invoices([unknown])

    assert classified["INV-902"] == "UNKNOWN_SUPPLIER"
    assert mismatches["INV-902"] is False


def test_duplicate_detection_normalizes_name_and_invoice_number():
    invoices, _expected = _load_benchmark()
    original = copy.deepcopy(_invoice(invoices, "INV-001"))
    varied = copy.deepcopy(original)
    varied["benchmark_id"] = "INV-903"
    varied["supplier_name"] = "  maroc   DIGITAL "
    varied["supplier_invoice_number"] = " fac-2026-0040 "

    classified, _mismatches = classify_invoices([varied, original])

    assert classified["INV-001"] is None
    assert classified["INV-903"] == "DUPLICATE_INVOICE"


def test_same_invoice_number_from_different_suppliers_is_not_a_duplicate():
    invoices, _expected = _load_benchmark()
    atlas = copy.deepcopy(_invoice(invoices, "INV-014"))
    euro = copy.deepcopy(_invoice(invoices, "INV-008"))
    atlas["benchmark_id"] = "INV-904"
    euro["benchmark_id"] = "INV-905"
    atlas["supplier_invoice_number"] = "FAC-SHARED-0001"
    euro["supplier_invoice_number"] = "fac-shared-0001"

    classified, mismatches = classify_invoices([euro, atlas])

    assert classified["INV-904"] is None
    assert classified["INV-905"] is None
    assert mismatches["INV-904"] is False
    assert mismatches["INV-905"] is False


def test_duplicate_detection_uses_benchmark_id_order():
    invoices, _expected = _load_benchmark()
    original = copy.deepcopy(_invoice(invoices, "INV-001"))
    later = copy.deepcopy(original)
    later["benchmark_id"] = "INV-921"

    classified, _mismatches = classify_invoices([later, original])

    assert classified["INV-001"] is None
    assert classified["INV-921"] == "DUPLICATE_INVOICE"


def test_classifier_ignores_expected_results():
    invoices, expected = _load_benchmark()
    before, _mismatches = classify_invoices(invoices)
    mutated = copy.deepcopy(expected)
    mutated[0]["primary_anomaly"] = "INCORRECT_VAT"
    mutated[0]["expected_status"] = "REJECT"

    after, _mismatches = classify_invoices(invoices)
    errors = validate_records(invoices, mutated)

    assert before == after
    assert any("INV-001" in error and "classified" in error for error in errors)


def test_multiple_anomalies_keep_priority_order():
    invoices, _expected = _load_benchmark()
    invoice = copy.deepcopy(_invoice(invoices, "INV-016"))
    invoice["benchmark_id"] = "INV-906"
    invoice["lines"][0]["quantity"] = 100
    invoice["lines"][0]["unit_price"] = Decimal("999.00")

    classified, _mismatches = classify_invoices([invoice])

    assert classified["INV-906"] == "INVOICE_QTY_EXCEEDS_ORDERED"


def test_float_quantity_is_rejected():
    invoices, _expected = _load_benchmark()
    invoice = copy.deepcopy(_invoice(invoices, "INV-016"))
    invoice["lines"][0]["quantity"] = 18.0

    with pytest.raises(TypeError, match="float"):
        classify_invoices([invoice])

    errors = check_invoice_totals(invoice)

    assert any("float" in error for error in errors)

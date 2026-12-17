import re
import subprocess
import sys
from pathlib import Path

import pytest
from pypdf import PdfReader

from scripts.invoice_pdf.assignment import (
    ASSIGNMENT,
    FAMILY_MEMBERS,
    TWO_PAGE_PLANS,
    page_count_for,
)
from scripts.invoice_pdf.errors import InvoiceGenerationError
from scripts.invoice_pdf.formatters import format_amount, format_date, format_quantity, format_rate
from scripts.generate_invoices import generate_invoices, main
from scripts.validate_benchmark import load_json

INVOICES = Path("data/benchmark/invoices.json")
EXPECTED_IDS = [f"INV-{number:03d}" for number in range(1, 31)]
FORBIDDEN = (
    "benchmark",
    "goods_receipt",
    "qty_received",
    "received_quantity",
    "INCORRECT_UNIT_PRICE",
    "INCORRECT_CURRENCY",
    "INCORRECT_VAT",
    "INVOICE_QTY_EXCEEDS",
    "MISSING_GOODS_RECEIPT",
    "UNKNOWN_SUPPLIER",
    "DUPLICATE_INVOICE",
    "ACCEPT",
    "REJECT",
    "SUP001",
    "SUP002",
    "SUP003",
    "SUP004",
    "SUP005",
    "SUP006",
    "SUP007",
    "SUP008",
)


def pages_text(path):
    reader = PdfReader(str(path))
    return [page.extract_text() or "" for page in reader.pages]


def joined(path):
    return "\n".join(pages_text(path))


def compact(text):
    return re.sub(r"\s+", " ", text)


def amount_count(text, amount):
    return len(re.findall(rf"(?<!\d){re.escape(amount)}(?!\d)", text))


def records_by_id():
    return {row["benchmark_id"]: row for row in load_json(INVOICES)}


def test_assignment_is_the_approved_distribution():
    assert set(ASSIGNMENT) == set(EXPECTED_IDS)
    assert {family: len(members) for family, members in FAMILY_MEMBERS.items()} == {
        "A": 6, "B": 6, "C": 6, "D": 6, "E": 6,
    }
    french = [item for item in ASSIGNMENT.values() if item["language"] == "fr"]
    assert len(french) == 15
    assert set(TWO_PAGE_PLANS) == set(FAMILY_MEMBERS["E"])
    repeated = {
        "INV-010": "D",
        "INV-011": "E",
        "INV-012": "C",
        "INV-017": "B",
    }
    assert {key: ASSIGNMENT[key]["family"] for key in repeated} == repeated


def test_invoice_fonts_are_stored_in_the_repository():
    from scripts.invoice_pdf.fonts import font_files

    root = Path(__file__).resolve().parents[1]
    files = font_files()
    assert [path.name for path in files] == [
        "DejaVuSans.ttf",
        "DejaVuSans-Bold.ttf",
        "DejaVuSerif.ttf",
        "DejaVuSerif-Bold.ttf",
    ]
    source = (root / "scripts" / "invoice_pdf" / "fonts.py").read_text(encoding="utf-8")
    assert "WINDIR" not in source
    assert "arial" not in source.lower()
    assert "times" not in source.lower()
    for path in files:
        assert path.is_file()
        assert path.resolve().is_relative_to(root / "fonts")


def test_shared_formatters_are_language_specific():
    assert format_amount("1650.00", "en") == "1,650.00"
    assert format_amount("10800.00", "fr") == "10 800,00"
    assert format_date("2026-07-20", "fr") == "20 juillet 2026"
    assert format_date("2026-09-29", "en") == "29 September 2026"
    assert format_rate("0.07", "en") == "7%"
    assert format_rate("0.20", "fr") == "20 %"


def test_all_thirty_pdfs_match_source_records(tmp_path):
    written = generate_invoices(EXPECTED_IDS, tmp_path, INVOICES)
    assert [path.name for path in written] == [f"{identifier}.pdf" for identifier in EXPECTED_IDS]
    records = records_by_id()

    for identifier in EXPECTED_IDS:
        path = tmp_path / f"{identifier}.pdf"
        record = records[identifier]
        language = ASSIGNMENT[identifier]["language"]
        text = joined(path)
        pages = pages_text(path)
        assert len(pages) == page_count_for(identifier)
        assert record["supplier_invoice_number"] in text
        assert record["supplier_name"] in text
        assert record["purchase_order_id"] in text
        assert format_date(record["invoice_date"], language) in text
        assert format_amount(record["net_amount"], language) in text
        assert format_amount(record["vat_amount"], language) in text
        assert format_amount(record["gross_amount"], language) in text
        for line in record["lines"]:
            quantity = format_quantity(line["quantity"])
            unit = format_amount(line["unit_price"], language)
            net = format_amount(line["net_amount"], language)
            assert f"{quantity} {unit}" in text or f"{quantity}  {unit}" in text
            assert net in text
            assert str(line["po_line_number"]) in text
        if language == "fr":
            assert "FACTURE" in text
            assert "TVA" in text
            assert "INVOICE" not in text
        else:
            assert "INVOICE" in text
            assert "VAT" in text
            assert "FACTURE" not in text
        folded = text.casefold()
        for token in FORBIDDEN:
            assert token.casefold() not in folded
        for other in EXPECTED_IDS:
            assert other not in text


def test_two_page_rows_and_totals_are_not_repeated(tmp_path):
    generate_invoices(list(TWO_PAGE_PLANS), tmp_path, INVOICES)
    records = records_by_id()
    for identifier, plan in TWO_PAGE_PLANS.items():
        record = records[identifier]
        language = ASSIGNMENT[identifier]["language"]
        pages = pages_text(tmp_path / f"{identifier}.pdf")
        by_number = {int(line["po_line_number"]): line for line in record["lines"]}
        for number in plan["page1"]:
            amount = format_amount(by_number[number]["net_amount"], language)
            assert amount_count(pages[0], amount) == 1
            assert amount_count(pages[1], amount) == 0
        for number in plan["page2"]:
            amount = format_amount(by_number[number]["net_amount"], language)
            assert amount_count(pages[1], amount) == 1
            assert amount_count(pages[0], amount) == 0
        gross = format_amount(record["gross_amount"], language)
        vat = format_amount(record["vat_amount"], language)
        assert amount_count(pages[0], gross) == 0
        assert amount_count(pages[0], vat) == 0
        assert amount_count(pages[1], gross) == 1
        assert amount_count(pages[1], vat) == 1
        heading = "Ligne" if language == "fr" else "Line"
        assert heading in pages[0]
        assert heading in pages[1]
        assert record["supplier_invoice_number"] in pages[0]
        assert record["supplier_invoice_number"] in pages[1]
        assert record["purchase_order_id"] in pages[0]
        assert record["purchase_order_id"] in pages[1]


def test_two_page_payment_terms_follow_the_approved_pages(tmp_path):
    generate_invoices(["INV-002", "INV-003", "INV-006", "INV-011"], tmp_path, INVOICES)
    english_terms = "Payment due within 30 days of the invoice date."
    french_terms = "Paiement à 30 jours à compter de la date de facture."

    first, second = pages_text(tmp_path / "INV-002.pdf")
    assert "Continued on page 2" in first
    assert english_terms not in compact(first)
    assert english_terms in compact(second)

    first, second = pages_text(tmp_path / "INV-003.pdf")
    assert "Suite en page 2" in first
    assert french_terms in compact(first)
    assert french_terms not in compact(second)

    first, second = pages_text(tmp_path / "INV-006.pdf")
    assert english_terms in compact(first)
    assert english_terms not in compact(second)

    first, second = pages_text(tmp_path / "INV-011.pdf")
    assert "Suite en page 2" in first
    assert french_terms not in compact(first)
    assert french_terms in compact(second)
    assert "4 800,00" in first
    assert "4 800,00" not in second
    assert "9 600,00" in second
    assert "9 600,00" not in first


def test_duplicate_pair_has_the_same_business_content_and_different_layouts(tmp_path):
    generate_invoices(["INV-001", "INV-021"], tmp_path, INVOICES)
    original = joined(tmp_path / "INV-001.pdf")
    duplicate = joined(tmp_path / "INV-021.pdf")
    shared = (
        "Maroc Digital",
        "FAC-2026-0040",
        "20 juillet 2026",
        "PO040",
        "MON001",
        "Monitor 24 inches",
        "1 500,00",
        "9 000,00",
        "1 800,00",
        "10 800,00",
    )
    for value in shared:
        assert value in original
        assert value in duplicate
    assert (tmp_path / "INV-001.pdf").read_bytes() != (tmp_path / "INV-021.pdf").read_bytes()


def test_partial_purchase_orders_keep_their_original_lines(tmp_path):
    generate_invoices(["INV-014", "INV-015", "INV-025"], tmp_path, INVOICES)
    atlas = joined(tmp_path / "INV-014.pdf")
    assert "Office Printer" in atlas
    assert "Wireless Mouse" not in atlas
    longer = joined(tmp_path / "INV-015.pdf")
    assert "Office Printer" in longer
    assert "Monitor 24 inches" in longer
    assert "USB Flash Drive" not in longer
    monitor = joined(tmp_path / "INV-025.pdf")
    assert "Monitor 24 inches" in monitor
    assert "USB" not in monitor
    assert "4 500,00" in monitor


def test_known_anomalous_values_are_printed_as_stored(tmp_path):
    generate_invoices(["INV-022", "INV-027", "INV-028"], tmp_path, INVOICES)
    wrong_price = joined(tmp_path / "INV-022.pdf")
    assert "1,650.00" in wrong_price
    assert "1,500.00" not in wrong_price
    short_receipt = joined(tmp_path / "INV-027.pdf")
    assert "15 100,00" in short_receipt
    assert "1 800,00" in short_receipt
    reduced_vat = joined(tmp_path / "INV-028.pdf")
    assert "VAT 7%" in reduced_vat
    assert "196.00" in reduced_vat
    assert "2,996.00" in reduced_vat


def test_generation_is_deterministic_and_leaves_other_files(tmp_path):
    sentinel = tmp_path / "notes.txt"
    sentinel.write_text("keep", encoding="utf-8")
    first = tmp_path / "a"
    second = tmp_path / "b"
    generate_invoices(["INV-011"], first, INVOICES)
    generate_invoices(["INV-011"], second, INVOICES)
    generate_invoices(["INV-010"], tmp_path, INVOICES)
    assert (first / "INV-011.pdf").read_bytes() == (second / "INV-011.pdf").read_bytes()
    assert sentinel.read_text(encoding="utf-8") == "keep"
    assert {path.name for path in tmp_path.iterdir()} == {"notes.txt", "a", "b", "INV-010.pdf"}


def test_unknown_or_invalid_records_write_nothing(tmp_path):
    with pytest.raises(InvoiceGenerationError, match="Unknown invoice records"):
        generate_invoices(["INV-999"], tmp_path, INVOICES)
    assert list(tmp_path.iterdir()) == []

    source = tmp_path / "invoices.json"
    text = INVOICES.read_text(encoding="utf-8")
    source.write_text(text.replace('"unit_price": 1500.00', '"removed_price": 1500.00', 1), encoding="utf-8")
    with pytest.raises(InvoiceGenerationError, match="missing fields"):
        generate_invoices(["INV-001"], tmp_path / "out", source)
    assert not (tmp_path / "out").exists()


def test_cli_supports_all_and_selected_ids(tmp_path):
    root = Path(__file__).resolve().parents[1]
    selected = subprocess.run(
        [sys.executable, "scripts/generate_invoices.py", "--ids", "INV-027", "--output", str(tmp_path)],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert selected.returncode == 0, selected.stderr
    assert (tmp_path / "INV-027.pdf").is_file()
    assert main(["--ids", "INV-404", "--output", str(tmp_path), "--invoices", str(INVOICES)]) == 1

    destination = tmp_path / "all"
    completed = subprocess.run(
        [sys.executable, "scripts/generate_invoices.py", "--all", "--output", str(destination)],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert len(list(destination.glob("*.pdf"))) == 30

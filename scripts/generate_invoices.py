"""Generate supplier-invoice PDFs from benchmark invoice records."""

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.invoice_pdf.assignment import PILOT_IDS, assignment_for
from scripts.invoice_pdf.document import prepare_invoice
from scripts.invoice_pdf.errors import InvoiceGenerationError
from scripts.invoice_pdf.templates import render_pdf
from scripts.validate_benchmark import parse_benchmark_json

DEFAULT_INVOICES = PROJECT_ROOT / "data" / "benchmark" / "invoices.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "invoices"


def load_invoice_index(path):
    payload = parse_benchmark_json(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise InvoiceGenerationError(f"{path} does not contain a list of invoices")
    index = {}
    for record in payload:
        if not isinstance(record, dict) or "benchmark_id" not in record:
            raise InvoiceGenerationError(f"{path} contains an invoice without benchmark_id")
        index[record["benchmark_id"]] = record
    return index


def generate_invoices(benchmark_ids, output_dir, invoices_path=DEFAULT_INVOICES):
    """Write one PDF per requested id. Other files in the directory stay in place."""

    index = load_invoice_index(invoices_path)
    missing = [benchmark_id for benchmark_id in benchmark_ids if benchmark_id not in index]
    if missing:
        raise InvoiceGenerationError(f"Unknown invoice records: {', '.join(missing)}")

    prepared = []
    for benchmark_id in benchmark_ids:
        assignment_for(benchmark_id)
        prepared.append(prepare_invoice(index[benchmark_id]))

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    written = []
    for benchmark_id, invoice in zip(benchmark_ids, prepared):
        path = destination / f"{benchmark_id}.pdf"
        if path.exists() and benchmark_id in PILOT_IDS:
            print(f"Replacing existing pilot PDF: {path}")
        render_pdf(invoice, path)
        written.append(path)
    return written


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate supplier invoice PDFs.")
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--all", action="store_true", help="Generate all 30 assigned invoices.")
    selection.add_argument("--ids", nargs="+", help="Generate the selected benchmark ids.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--invoices", type=Path, default=DEFAULT_INVOICES)
    args = parser.parse_args(argv)
    identifiers = [f"INV-{number:03d}" for number in range(1, 31)] if args.all else args.ids

    try:
        written = generate_invoices(identifiers, args.output, args.invoices)
    except InvoiceGenerationError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    for path in written:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())

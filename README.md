# invoice-reconciliation-agent

This repository contains the Phase 2 reference data and supplier-invoice PDFs for a fictional invoice-reconciliation benchmark.

The working tree currently includes:

- ERP reference data in `data/erp/`
- 30 printable invoice records and their expected reconciliation results in `data/benchmark/`
- 30 generated supplier PDFs in `data/invoices/`
- validators, a ReportLab PDF generator, and tests

No reconciliation agent is implemented. `src/agent/__init__.py` is an empty package. There is no PDF extraction pipeline, model client, confidence score, or page-region output.

## Install

Run these commands from the repository root.

Create a virtual environment, then install the runtime libraries and pytest:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

`requirements.txt` lists the runtime packages used to generate and read PDFs: ReportLab and pypdf. `requirements-dev.txt` installs those packages and pytest. Installing `requirements.txt` alone does not install pytest.

On a machine where `python` already points at the virtual environment, the same install is:

```text
python -m pip install -r requirements-dev.txt
```

## Check the data and tests

From the repository root, using the virtual environment:

```powershell
.\.venv\Scripts\python.exe scripts/validate_erp.py
.\.venv\Scripts\python.exe scripts/validate_benchmark.py
.\.venv\Scripts\python.exe -m pytest
```

`scripts/validate_erp.py` checks the CSV files and prints `ERP VALIDATION PASSED` when they pass. `scripts/validate_benchmark.py` checks the JSON benchmark against those CSVs and prints `BENCHMARK VALIDATION PASSED` when it passes. `pytest` runs `tests/test_validate_erp.py`, `tests/test_benchmark.py`, and `tests/test_generate_invoices.py`. Run pytest from the repository root so the `scripts` package imports resolve.

## Regenerate the PDFs

```powershell
.\.venv\Scripts\python.exe scripts/generate_invoices.py --all
.\.venv\Scripts\python.exe scripts/generate_invoices.py --ids INV-001 INV-022
```

`--all` overwrites the invoice PDFs already in the output directory. With the default `--output`, that means every existing `data/invoices/INV-001.pdf` through `data/invoices/INV-030.pdf` is replaced. Copy that directory first if those files should be kept.

`--ids` writes only the requested files and replaces a requested PDF when that file already exists. `--all` and `--ids` cannot be combined. `--output` changes the destination directory, and `--invoices` changes the source JSON file. Both default to the paths above.

The generator reads `data/benchmark/invoices.json` only. It does not read `expected_results.json` or the ERP CSVs.

## Repository map

| Path | Purpose |
|---|---|
| `data/erp/suppliers.csv` | Eight suppliers: id, legal name, ICE, currency, and VAT rate. |
| `data/erp/purchase_orders.csv` | 40 purchase orders and 75 order lines. |
| `data/erp/goods_receipts.csv` | 71 goods-receipt lines. |
| `data/benchmark/invoices.json` | Printable source for the 30 invoices. |
| `data/benchmark/expected_results.json` | Expected `ACCEPT` or `REJECT` result for each invoice. |
| `data/benchmark/README.md` | Field definitions, duplicate rule, anomaly priority, and the approved distribution. |
| `data/benchmark/invoice_scenarios.json` | Empty file. No script reads it. It is not part of the benchmark. |
| `data/invoices/` | Generated PDFs, `INV-001.pdf` through `INV-030.pdf`. |
| `fonts/` | DejaVu Sans, DejaVu Sans Bold, DejaVu Serif, DejaVu Serif Bold, and `fonts/LICENSE`. |
| `scripts/generate_erp.py` | Rebuilds the three CSV files. Running it overwrites the current fixture. |
| `scripts/validate_erp.py` | Read-only ERP checks. |
| `scripts/validate_benchmark.py` | Read-only benchmark checks. |
| `scripts/generate_invoices.py` | PDF generator command line. |
| `scripts/invoice_pdf/` | Layout assignment, formatting, fonts, letterhead, and the five renderers. |
| `tests/test_validate_erp.py` | Synthetic ERP date and cumulative-receipt tests. |
| `tests/test_benchmark.py` | Benchmark schema, money, duplicates, and anomaly priority. |
| `tests/test_generate_invoices.py` | PDF assignment, fonts, and generated text. |
| `src/agent/__init__.py` | Empty package. |
| `docs/phase-2.md` | PDF families, page splits, fonts, and generation limits. |
| `requirements.txt` | Runtime dependencies. |
| `requirements-dev.txt` | Runtime dependencies plus pytest. |
| `LICENSE` | MIT license for this project. |

## ERP reference data

The CSV files are the reference data. `scripts/validate_erp.py` checks unique supplier, receipt, and purchase-order line ids; supplier references; receipt quantities and dates; cumulative received quantities; and one shared order date per purchase order.

`scripts/generate_erp.py` can rebuild the CSVs. Its `main()` function seeds `random.seed(42)` and sets `REFERENCE_DATE = date.today()`, then overwrites all three files. A later run can therefore change dates. Use the validator to inspect the files. Do not rerun the generator when the current fixture should stay unchanged.

## Benchmark

The benchmark has three separate layers:

1. `invoices.json` holds only information that can be printed on a supplier invoice, plus the internal `benchmark_id`.
2. The ERP CSVs hold supplier ids, ICE, ordered quantities, ERP prices, and goods receipts.
3. `expected_results.json` holds the expected status, primary anomaly, secondary notes, and duplicate link.

`scripts/validate_benchmark.py` joins a printed line to an ERP line with `(purchase_order_id, po_line_number)`. It classifies each invoice and compares that classification with `expected_results.json`. The approved distribution is:

| Result | Count | Invoices |
|---|---:|---|
| `ACCEPT` | 20 | `INV-001` to `INV-020` |
| `DUPLICATE_INVOICE` | 1 | `INV-021` |
| `INCORRECT_UNIT_PRICE` | 2 | `INV-022`, `INV-023` |
| `INVOICE_QTY_EXCEEDS_ORDERED` | 2 | `INV-024`, `INV-025` |
| `MISSING_GOODS_RECEIPT` | 1 | `INV-026` |
| `INVOICE_QTY_EXCEEDS_RECEIVED` | 1 | `INV-027` |
| `INCORRECT_VAT` | 1 | `INV-028` |
| `UNKNOWN_SUPPLIER` | 1 | `INV-029` |
| `INCORRECT_CURRENCY` | 1 | `INV-030` |

Field definitions, the duplicate key, anomaly priority, and the `Decimal` rounding rule are in `data/benchmark/README.md`.

## PDF generation

`scripts/generate_invoices.py` builds one A4 PDF per requested invoice. Odd invoice numbers are French and even invoice numbers are English. Five layout families contain six invoices each. Family E is the six two-page invoices: `INV-002`, `INV-003`, `INV-004`, `INV-005`, `INV-006`, and `INV-011`. The other 24 invoices are one page.

The fonts are the DejaVu files in `fonts/`. Generation does not look up Windows font directories. The layout assignment, payment-term placement, and known limits are documented in `docs/phase-2.md`.

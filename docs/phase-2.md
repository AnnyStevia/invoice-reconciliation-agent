# Phase 2 PDF generation

This document describes the supplier PDFs that `scripts/generate_invoices.py` writes from `data/benchmark/invoices.json`.

The generator, the five layouts, the vendored fonts, and the 30 PDFs in `data/invoices/` exist. A reconciliation agent, PDF text extraction, and model-based field extraction do not exist. `src/agent/__init__.py` is empty.

## Command

From the repository root, after installing `requirements.txt` or `requirements-dev.txt`:

```powershell
.\.venv\Scripts\python.exe scripts/generate_invoices.py --all
.\.venv\Scripts\python.exe scripts/generate_invoices.py --ids INV-001 INV-010
```

`--all` and `--ids` are mutually exclusive, and one of them is required. `--all` writes `INV-001.pdf` through `INV-030.pdf` in numeric order. `--ids` writes one PDF per listed benchmark id. `--output` defaults to `data/invoices`. `--invoices` defaults to `data/benchmark/invoices.json`.

If `INV-001.pdf`, `INV-022.pdf`, or `INV-027.pdf` already exists, the command prints `Replacing existing pilot PDF` before replacing that file. Other existing files in the output directory are left in place.

An unknown id or an invalid record raises `InvoiceGenerationError`, prints the message to standard error, and returns exit code 1. The generator validates every requested record before it creates the output directory or writes a PDF.

## What the generator reads

`generate_invoices()` loads the JSON with `parse_benchmark_json()` from `scripts/validate_benchmark.py`, so monetary values are `Decimal` values rather than binary floats. `prepare_invoice()` in `scripts/invoice_pdf/document.py` then checks the record and copies the stored amounts onto the page. It does not recalculate line or header totals for display.

The printable record contains the supplier name, supplier invoice number, purchase-order id, formatted date, currency, VAT rate, header amounts, and lines. Each printed line keeps its original `po_line_number`, SKU, description, quantity, unit price, and net amount. `benchmark_id` is not printed. Expected anomaly labels, supplier ids, ICE numbers, receipt ids, and received quantities are not printed.

Letterhead addresses, telephone numbers, the buyer `Atelier Horizon SARL`, and the payment sentence come from `scripts/invoice_pdf/stationery.py` and `scripts/invoice_pdf/formatters.py`. They are not fields in `invoices.json`.

The French payment sentence is `Paiement à 30 jours à compter de la date de facture.` The English payment sentence is `Payment due within 30 days of the invoice date.`

## Language and families

`scripts/invoice_pdf/assignment.py` assigns the language from the invoice number. An odd number is French. An even number is English. That gives 15 French invoices and 15 English invoices.

`render_pdf()` in `scripts/invoice_pdf/templates.py` selects one renderer from the family:

| Family | Renderer | Layout | Invoices |
|---|---|---|---|
| A | `render_minimalist` | Sans-serif, single rules | `INV-001`, `INV-013`, `INV-018`, `INV-022`, `INV-026`, `INV-030` |
| B | `render_modern` | Colored header and totals | `INV-007`, `INV-014`, `INV-017`, `INV-019`, `INV-023`, `INV-027` |
| C | `render_traditional` | Serif text inside a double border | `INV-008`, `INV-012`, `INV-015`, `INV-020`, `INV-024`, `INV-028` |
| D | `render_dense` | Compact grid | `INV-009`, `INV-010`, `INV-016`, `INV-021`, `INV-025`, `INV-029` |
| E | `render_extended` | Two pages | `INV-002`, `INV-003`, `INV-004`, `INV-005`, `INV-006`, `INV-011` |

Families A, B, D, and E use DejaVu Sans. Family C uses DejaVu Serif. Family B also uses a supplier accent color from `ACCENTS` in `scripts/invoice_pdf/stationery.py`.

`INV-001` and `INV-021` carry the same printed business content, including `FAC-2026-0040`. They use different families: A and D. The tests check that the business strings match and that the PDF bytes differ.

## Two-page invoices

Only family E has two pages. The other 24 invoices have one page. `TWO_PAGE_PLANS` splits lines by the original purchase-order line number. The same product row is not drawn on both pages. Column headings are repeated on page 2. The supplier name, supplier invoice number, and purchase-order id appear on both pages. Header totals are drawn once, after the last product row, which is on page 2.

| Invoice | Page 1 lines | Page 2 lines | Payment terms |
|---|---|---|---|
| `INV-002` | 1, 2 | 3 | On page 2, under the totals |
| `INV-003` | 1 | 2, 3 | On page 1, above the continuation bar |
| `INV-004` | 1, 2 | 3 | On page 2, beside the totals |
| `INV-005` | 1 | 2, 3 | On page 2, below the totals with a larger gap |
| `INV-006` | 1 | 2 | On page 1, beside the product row |
| `INV-011` | 1 | 2 | On page 2, below the totals with a larger gap |

Page 1 ends with the continuation line `Suite en page 2` or `Continued on page 2`. Page 2 starts with a continuation header that repeats the supplier, document title, invoice number, purchase order, and page label.

## Fonts

`register_fonts()` in `scripts/invoice_pdf/fonts.py` loads these files from `fonts/`:

- `DejaVuSans.ttf`
- `DejaVuSans-Bold.ttf`
- `DejaVuSerif.ttf`
- `DejaVuSerif-Bold.ttf`

`fonts/LICENSE` is the DejaVu license and must stay with those files. The generator does not open a Windows `Fonts` directory. French accents and other characters covered by DejaVu, including the letterhead spelling `Alcalá`, are drawn with these fonts.

ReportLab is called with `invariant=1` and `pageCompression=1`. The PDF title is the supplier invoice number. The PDF author is the supplier name.

## Tests

`tests/test_generate_invoices.py` builds PDFs in a temporary directory. It checks the family assignment, the vendored font paths, French and English formatting, the text of all 30 invoices against `invoices.json`, two-page row placement, payment-term pages, the `INV-001` / `INV-021` pair, partial purchase orders, stored anomalous values, deterministic output, and the command line.

The PDF tests do not modify `data/invoices/`. Regenerating the checked-in PDFs is a separate `scripts/generate_invoices.py --all` run.

## Layout limits

The renderers align content from the top of the page. A one-row or two-row invoice therefore leaves the lower part of the A4 page blank. The two-page continuation bar sits with the page 1 table rather than at the bottom edge. Rows are not stretched and blank product rows are not added.

Family B and family C print the supplier initials from `stationery.py`: family B inside the header badge, and family C centered above the supplier name.

Amounts on the page are the amounts stored in `invoices.json`. A stored anomaly, such as the unit price on `INV-022`, the quantity on `INV-027`, or the VAT rate on `INV-028`, is printed as stored.

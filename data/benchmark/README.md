# Invoice benchmark

This directory holds the approved 30-invoice reconciliation benchmark. The records are structured data only. Supplier PDFs are generated separately into `data/invoices/` by `scripts/generate_invoices.py`. Their layouts are described in `docs/phase-2.md`.

`invoice_scenarios.json` in this directory is empty. No validator, test, or generator reads it. It is not part of the benchmark.

The benchmark has three layers. They are not stored in the same records.

## 1. Supplier invoice source

`invoices.json` is a JSON array of 30 documents, ordered `INV-001` through `INV-030`.

Each record is information that can be printed on a supplier invoice, plus `benchmark_id`. `benchmark_id` is the dataset key. It is not a supplier's own invoice number.

| Field | Meaning |
|---|---|
| `benchmark_id` | Internal id, `INV-001` to `INV-030`. |
| `supplier_invoice_number` | Number printed on the supplier invoice. |
| `supplier_name` | Name printed on the invoice. |
| `purchase_order_id` | Buyer's purchase-order reference printed on the invoice. |
| `invoice_date` | ISO date. |
| `currency` | Currency printed on the invoice. Amounts are not converted. |
| `vat_rate` | VAT rate printed on the invoice. |
| `lines` | Printed invoice lines. |
| `net_amount` | Header net total. |
| `vat_amount` | Header VAT total. |
| `gross_amount` | Header gross total. |

Each line:

| Field | Meaning |
|---|---|
| `po_line_number` | Buyer's purchase-order line number, printed as a reference. |
| `sku` | Product code printed on the line. |
| `description` | Product description printed on the line. |
| `quantity` | Quantity billed. |
| `unit_price` | Unit price billed. |
| `net_amount` | `quantity × unit_price`. |
| `vat_amount` | `net_amount × vat_rate`. |
| `gross_amount` | `net_amount + vat_amount`. |

Known supplier names are copied from `data/erp/suppliers.csv`. `INV-029` prints the fictional name `Sahara Import`. That supplier is not in the ERP.

`INV-021` is an exact printed copy of `INV-001`. Both show supplier `Maroc Digital` and invoice number `FAC-2026-0040`. Only `benchmark_id` differs.

Invoice records do not contain `supplier_id`, `goods_receipt_ids`, `received_quantity`, or `ordered_quantity`. The validator rejects those fields.

## 2. ERP reference data

The ERP stays in the CSV files:

- `data/erp/suppliers.csv` holds supplier id, legal name, ICE, currency, and VAT rate.
- `data/erp/purchase_orders.csv` holds ordered quantity, ERP unit price, currency, and the supplier id.
- `data/erp/goods_receipts.csv` holds receipt ids and received quantities.

Validation joins a printed line to the ERP with `(purchase_order_id, po_line_number)`. It does not read receipt facts from the invoice. A printed supplier name is resolved to the master with leading and trailing whitespace removed, repeated spaces collapsed, and Unicode case folding. The resolved `supplier_id` must equal the purchase order's `supplier_id`. A known supplier on another supplier's purchase order is rejected as inconsistent fixture data. It is not `ACCEPT` and it is not `UNKNOWN_SUPPLIER`. No anomaly code is added for that case.

## 3. Expected reconciliation results

`expected_results.json` is the evaluation ground truth. It is not invoice content and it is not copied from the ERP.

| Field | Meaning |
|---|---|
| `benchmark_id` | Same id as the invoice. |
| `expected_status` | `ACCEPT` or `REJECT`. |
| `primary_anomaly` | Anomaly code, or `null` when the invoice is accepted. |
| `secondary_observations` | Notes that must not be treated as extra planted anomalies. |
| `duplicate_of` | `INV-001` for `INV-021`. `null` for every other invoice. |

`scripts/validate_benchmark.py` compares its own classification with this file. No reconciliation agent is implemented. Receipt quantities and ERP prices used for that classification come from the CSV files.

## Duplicate identity

Invoices are classified in `benchmark_id` order, so the original does not depend on the JSON array order. `INV-001` is the original and `INV-021` is the duplicate.

Supplier names are trimmed, internal whitespace is collapsed, and the result is case-folded. Invoice numbers are trimmed and case-folded. A known supplier is then keyed by `(supplier_id, normalized_invoice_number)`. An unknown supplier is keyed by `(normalized_supplier_name, normalized_invoice_number)`. The same invoice number from two different known suppliers is not a duplicate.

## Anomaly priority

The classifier records every rule that the invoice violates, then keeps the first code in this list:

1. The normalized printed supplier name does not resolve to `suppliers.csv`: `UNKNOWN_SUPPLIER`.
2. The same supplier identity and normalized invoice number already occurred on a lower `benchmark_id`: `DUPLICATE_INVOICE`.
3. Any billed quantity is above the ordered quantity: `INVOICE_QTY_EXCEEDS_ORDERED`.
4. Any billed line has no goods-receipt row: `MISSING_GOODS_RECEIPT`.
5. Any billed line has a receipt and the billed quantity is above the received quantity: `INVOICE_QTY_EXCEEDS_RECEIVED`.
6. Any unit price differs from the purchase-order price: `INCORRECT_UNIT_PRICE`.
7. Invoice currency differs from the purchase-order currency: `INCORRECT_CURRENCY`.
8. VAT rate differs from the supplier master rate: `INCORRECT_VAT`.
9. Otherwise: `ACCEPT`, with `primary_anomaly` null.

One line is enough to raise a line-level code. A second violation does not change the selected code: the earlier rule wins. `INV-024` and `INV-025` are also above the received quantity, and the selected code remains `INVOICE_QTY_EXCEEDS_ORDERED`. `INV-026` has no receipt row, so the selected code remains `MISSING_GOODS_RECEIPT`.

## Approved distribution

| Result | Count | Invoices |
|---|---:|---|
| `ACCEPT` | 20 | `INV-001` to `INV-020` |
| `INCORRECT_UNIT_PRICE` | 2 | `INV-022`, `INV-023` |
| `INVOICE_QTY_EXCEEDS_ORDERED` | 2 | `INV-024`, `INV-025` |
| `MISSING_GOODS_RECEIPT` | 1 | `INV-026` |
| `INVOICE_QTY_EXCEEDS_RECEIVED` | 1 | `INV-027` |
| `DUPLICATE_INVOICE` | 1 | `INV-021` |
| `INCORRECT_VAT` | 1 | `INV-028` |
| `UNKNOWN_SUPPLIER` | 1 | `INV-029` |
| `INCORRECT_CURRENCY` | 1 | `INV-030` |

## Money

Monetary amounts and VAT rates are JSON numbers, not strings. They are written with two decimal places, for example `1500.00` and `0.20`.

The loader uses `json.loads(..., parse_float=Decimal)`. Calculations stay in `Decimal`. Quantities that are whole numbers remain integers.

Rounding to two decimal places uses `ROUND_HALF_UP`. A remainder of exactly half a cent rounds away from zero: `1.225` becomes `1.23`, and `1.005` becomes `1.01`. The approved invoices do not contain a half-cent remainder; their stored totals are unchanged.

Header totals are the sum of the line totals. Line net is `quantity × unit_price`. Line VAT is `net × vat_rate`. Line gross is `net + VAT`.

## Checks

From the repository root:

```powershell
.\.venv\Scripts\python.exe scripts/validate_benchmark.py
```

The script reloads both JSON files, recomputes the amounts, classifies each invoice from the ERP CSVs, and compares that classification with `expected_results.json`. A passing run prints `BENCHMARK VALIDATION PASSED`.

## Generated PDFs

The PDF generator reads `invoices.json` and does not read `expected_results.json`. It prints the stored invoice fields. It does not print `benchmark_id`, anomaly labels, supplier ids, or receipt facts.

Regenerate the 30 files in `data/invoices/` with:

```powershell
.\.venv\Scripts\python.exe scripts/generate_invoices.py --all
```

The family assignment and page splits are in `scripts/invoice_pdf/assignment.py` and are explained in `docs/phase-2.md`.

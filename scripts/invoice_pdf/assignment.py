"""Approved layout assignment for the 30 benchmark invoices."""

from scripts.invoice_pdf.errors import InvoiceGenerationError

FAMILY_MEMBERS = {
    "A": ("INV-001", "INV-013", "INV-018", "INV-022", "INV-026", "INV-030"),
    "B": ("INV-007", "INV-014", "INV-017", "INV-019", "INV-023", "INV-027"),
    "C": ("INV-008", "INV-012", "INV-015", "INV-020", "INV-024", "INV-028"),
    "D": ("INV-009", "INV-010", "INV-016", "INV-021", "INV-025", "INV-029"),
    "E": ("INV-002", "INV-003", "INV-004", "INV-005", "INV-006", "INV-011"),
}

# Page splits use the original purchase-order line numbers.
TWO_PAGE_PLANS = {
    "INV-002": {
        "page1": (1, 2),
        "page2": (3,),
        "terms": "page2_under_totals",
    },
    "INV-003": {
        "page1": (1,),
        "page2": (2, 3),
        "terms": "page1_above_continuation",
    },
    "INV-004": {
        "page1": (1, 2),
        "page2": (3,),
        "terms": "page2_beside_totals",
    },
    "INV-005": {
        "page1": (1,),
        "page2": (2, 3),
        "terms": "page2_footer",
    },
    "INV-006": {
        "page1": (1,),
        "page2": (2,),
        "terms": "page1_beside_row",
    },
    "INV-011": {
        "page1": (1,),
        "page2": (2,),
        "terms": "page2_footer",
    },
}

PILOT_IDS = ("INV-001", "INV-022", "INV-027")


def _build_assignment():
    assignment = {}
    for family, identifiers in FAMILY_MEMBERS.items():
        for benchmark_id in identifiers:
            number = int(benchmark_id.split("-")[1])
            assignment[benchmark_id] = {
                "family": family,
                "language": "fr" if number % 2 else "en",
            }
    expected = {f"INV-{number:03d}" for number in range(1, 31)}
    if set(assignment) != expected:
        raise InvoiceGenerationError("layout assignment does not cover INV-001 through INV-030")
    if set(TWO_PAGE_PLANS) != set(FAMILY_MEMBERS["E"]):
        raise InvoiceGenerationError("two-page plans must match family E")
    for family, identifiers in FAMILY_MEMBERS.items():
        if len(identifiers) != 6 or len(set(identifiers)) != 6:
            raise InvoiceGenerationError(f"family {family} must contain six invoices")
    return assignment


ASSIGNMENT = _build_assignment()


def assignment_for(benchmark_id):
    try:
        return ASSIGNMENT[benchmark_id]
    except KeyError as exc:
        raise InvoiceGenerationError(f"{benchmark_id}: no invoice layout is assigned") from exc


def page_count_for(benchmark_id):
    assignment_for(benchmark_id)
    return 2 if benchmark_id in TWO_PAGE_PLANS else 1

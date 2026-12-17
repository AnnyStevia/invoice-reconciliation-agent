"""Shared French and English invoice formatting."""

from decimal import Decimal

from scripts.invoice_pdf.errors import InvoiceGenerationError
from scripts.validate_benchmark import quantize_money

MONTHS = {
    "fr": (
        "janvier", "février", "mars", "avril", "mai", "juin",
        "juillet", "août", "septembre", "octobre", "novembre", "décembre",
    ),
    "en": (
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ),
}

LABELS = {
    "fr": {
        "document": "FACTURE",
        "number": "Numéro de facture",
        "date": "Date de facture",
        "po": "Bon de commande",
        "currency": "Devise",
        "from": "Émetteur",
        "bill_to": "Facturé à",
        "continued": "Suite en page 2",
        "page1": "Page 1 sur 2",
        "page2": "Page 2 sur 2",
        "terms_title": "Conditions de paiement",
        "terms": "Paiement à 30 jours à compter de la date de facture.",
        "columns": ("Ligne", "Réf.", "Désignation", "Qté", "Prix unitaire HT", "Montant HT"),
        "numeric": (False, False, False, True, True, True),
    },
    "en": {
        "document": "INVOICE",
        "number": "Invoice number",
        "date": "Invoice date",
        "po": "Purchase order",
        "currency": "Currency",
        "from": "From",
        "bill_to": "Bill to",
        "continued": "Continued on page 2",
        "page1": "Page 1 of 2",
        "page2": "Page 2 of 2",
        "terms_title": "Payment terms",
        "terms": "Payment due within 30 days of the invoice date.",
        "columns": ("Line", "SKU", "Description", "Qty", "Unit price", "Amount"),
        "numeric": (False, False, False, True, True, True),
    },
}


def format_amount(value, language):
    """Format a stored decimal amount. French uses a space and a comma."""

    quantized = quantize_money(value)
    sign = "-" if quantized < 0 else ""
    whole, fraction = f"{abs(quantized):.2f}".split(".")
    groups = []
    while whole:
        groups.append(whole[-3:])
        whole = whole[:-3]
    separator = " " if language == "fr" else ","
    decimal = "," if language == "fr" else "."
    return f"{sign}{separator.join(reversed(groups))}{decimal}{fraction}"


def format_rate(value, language):
    percent = quantize_money(Decimal(value) * Decimal("100"))
    if percent == percent.to_integral_value():
        number = str(int(percent))
    else:
        number = format_amount(percent, language)
    return f"{number} %" if language == "fr" else f"{number}%"


def format_date(iso_date, language):
    year, month, day = iso_date.split("-")
    month_name = MONTHS[language][int(month) - 1]
    return f"{int(day)} {month_name} {year}"


def format_quantity(value):
    if isinstance(value, float) or isinstance(value, bool):
        raise InvoiceGenerationError(f"invalid quantity: {value!r}")
    number = Decimal(value)
    if number != number.to_integral_value():
        raise InvoiceGenerationError(f"quantity is not a whole number: {value}")
    return str(int(number))


def total_label(kind, invoice):
    labels = LABELS[invoice["language"]]
    currency = invoice["currency"]
    if kind == "net":
        name = "Total HT" if invoice["language"] == "fr" else "Net"
    elif kind == "vat":
        name = "TVA" if invoice["language"] == "fr" else "VAT"
        return f"{name} {format_rate(invoice['vat_rate'], invoice['language'])}"
    else:
        name = "Total TTC" if invoice["language"] == "fr" else "Amount due"
    return f"{name} ({currency})"


def labels_for(invoice):
    return LABELS[invoice["language"]]

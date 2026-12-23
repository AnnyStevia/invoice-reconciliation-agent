"""Register the DejaVu fonts shipped with this project."""

from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from scripts.invoice_pdf.errors import InvoiceGenerationError

SANS = "InvoiceSans"
SANS_BOLD = "InvoiceSans-Bold"
SERIF = "InvoiceSerif"
SERIF_BOLD = "InvoiceSerif-Bold"

FONT_DIR = Path(__file__).resolve().parents[2] / "fonts"
FONT_FILES = {
    SANS: "DejaVuSans.ttf",
    SANS_BOLD: "DejaVuSans-Bold.ttf",
    SERIF: "DejaVuSerif.ttf",
    SERIF_BOLD: "DejaVuSerif-Bold.ttf",
}

_REGISTERED = False


def font_files():
    """Return the vendored font paths in registration order."""

    return [FONT_DIR / name for name in FONT_FILES.values()]


def register_fonts():
    """Register DejaVu Sans and DejaVu Serif for invoice text."""

    global _REGISTERED
    if _REGISTERED:
        return
    for font_name, file_name in FONT_FILES.items():
        path = FONT_DIR / file_name
        if not path.is_file():
            raise InvoiceGenerationError(f"Missing vendored font: {path}")
        pdfmetrics.registerFont(TTFont(font_name, str(path)))
    _REGISTERED = True

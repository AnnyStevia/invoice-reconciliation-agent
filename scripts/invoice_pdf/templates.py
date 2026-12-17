"""Five supplier-invoice layouts. Business amounts are drawn from the record only."""

from reportlab.lib.colors import Color, white
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas

from scripts.invoice_pdf.errors import InvoiceGenerationError
from scripts.invoice_pdf.fonts import (
    SANS,
    SANS_BOLD,
    SERIF,
    SERIF_BOLD,
    register_fonts,
)
from scripts.invoice_pdf.formatters import (
    format_amount,
    format_quantity,
    labels_for,
    total_label,
)
from scripts.invoice_pdf.stationery import ACCENTS, buyer_block, supplier_block

PAGE_WIDTH, PAGE_HEIGHT = A4
INK = Color(0.12, 0.13, 0.14)
MUTED = Color(0.38, 0.40, 0.42)
RULE = Color(0.75, 0.76, 0.78)
HAIRLINE = Color(0.82, 0.83, 0.85)


def render_pdf(invoice, path):
    register_fonts()
    document = canvas.Canvas(
        str(path),
        pagesize=A4,
        invariant=1,
        pageCompression=1,
    )
    document.setTitle(invoice["supplier_invoice_number"])
    document.setAuthor(invoice["supplier_name"])
    {
        "A": render_minimalist,
        "B": render_modern,
        "C": render_traditional,
        "D": render_dense,
        "E": render_extended,
    }[invoice["family"]](document, invoice)
    document.save()


def render_minimalist(document, invoice):
    style = _style(
        SANS, SANS_BOLD, margin=50, row_height=28, header_size=9, body_size=10,
        meta_label=8, meta_value=10,
    )
    left, right, width = _edges(style["margin"])
    labels = labels_for(invoice)
    y = PAGE_HEIGHT - 54
    document.setFillColor(INK)
    document.setFont(SANS_BOLD, 18)
    document.drawString(left, y, invoice["supplier_name"])
    document.setFont(SANS, 12)
    document.drawRightString(right, y, labels["document"])
    y = _wrapped_lines(
        document, _contact_lines(invoice), SANS, 9, left, y - 20, 300, MUTED,
    )
    y -= 10
    _rule(document, left, right, y, 0.6, INK)
    y = _meta_row(document, invoice, left, width, y - 24, style)
    y -= 10
    _rule(document, left, right, y, 0.3, HAIRLINE)
    y = _parties(document, invoice, left, y - 26, style, column_width=240, size=9, gap=13)
    bottom = _table(document, invoice, invoice["lines"], left, width, y - 22, style)
    _close(document, invoice, left, right, bottom, 250, style, mode="plain")


def render_modern(document, invoice):
    accent = ACCENTS[invoice["supplier_name"]]
    style = _style(
        SANS, SANS_BOLD, margin=40, row_height=24, header_size=8, body_size=9,
        header_fill=accent, header_text=white, accent=accent, emphasize=True,
    )
    left, right, width = _edges(style["margin"])
    labels = labels_for(invoice)
    document.setFillColor(accent)
    document.rect(0, PAGE_HEIGHT - 112, PAGE_WIDTH, 112, stroke=0, fill=1)
    document.setFillColor(white)
    document.roundRect(left, PAGE_HEIGHT - 86, 46, 46, 6, stroke=0, fill=1)
    document.setFillColor(accent)
    document.setFont(SANS_BOLD, 13)
    document.drawCentredString(left + 23, PAGE_HEIGHT - 68, _initials(invoice))
    document.setFillColor(white)
    _fit(
        document, invoice["supplier_name"], SANS_BOLD, 16,
        left + 58, PAGE_HEIGHT - 62, right - left - 180,
    )
    document.setFont(SANS, 8)
    document.drawString(left + 58, PAGE_HEIGHT - 80, _contact_lines(invoice)[0])
    document.setFont(SANS_BOLD, 20)
    document.drawRightString(right, PAGE_HEIGHT - 64, labels["document"])

    y = PAGE_HEIGHT - 132
    document.setFillColor(Color(accent.red, accent.green, accent.blue, alpha=0.08))
    document.rect(0, y - 36, PAGE_WIDTH, 48, stroke=0, fill=1)
    _meta_row(document, invoice, left, width, y - 4, style)
    y = _parties(document, invoice, left, y - 62, style, column_width=240)
    bottom = _table(document, invoice, invoice["lines"], left, width, y - 18, style)
    _close(document, invoice, left, right, bottom, 250, style, mode="accent")


def render_traditional(document, invoice):
    style = _style(
        SERIF, SERIF_BOLD, margin=48, row_height=20, header_size=8, body_size=9,
        header_fill=Color(0.93, 0.93, 0.93), header_text=INK, grid=True,
    )
    document.setStrokeColor(INK)
    document.setLineWidth(1.3)
    document.rect(26, 26, PAGE_WIDTH - 52, PAGE_HEIGHT - 52, stroke=1, fill=0)
    document.setLineWidth(0.4)
    document.rect(32, 32, PAGE_WIDTH - 64, PAGE_HEIGHT - 64, stroke=1, fill=0)
    left, right, width = _edges(style["margin"])
    labels = labels_for(invoice)
    document.setFillColor(INK)
    document.setFont(SERIF_BOLD, 12)
    document.drawCentredString(PAGE_WIDTH / 2, PAGE_HEIGHT - 58, _initials(invoice))
    document.setFont(SERIF_BOLD, 16)
    document.drawCentredString(PAGE_WIDTH / 2, PAGE_HEIGHT - 78, invoice["supplier_name"])
    y = _centered_lines(
        document, _contact_lines(invoice), SERIF, 8, PAGE_HEIGHT - 94, MUTED,
    )
    y -= 8
    _rule(document, left, right, y, 0.5, INK)
    document.setFont(SERIF_BOLD, 13)
    document.setFillColor(INK)
    document.drawCentredString(PAGE_WIDTH / 2, y - 18, labels["document"])
    y = _meta_stack(document, invoice, left, y - 40, style)
    buyer_top = PAGE_HEIGHT - 214
    buyer_height = 78
    _buyer_box(document, invoice, right - 210, buyer_top, 210, buyer_height, style)
    table_top = min(y - 16, buyer_top - buyer_height - 14)
    bottom = _table(document, invoice, invoice["lines"], left, width, table_top, style)
    _close(document, invoice, left, right, bottom, 240, style, mode="plain")


def render_dense(document, invoice):
    style = _style(
        SANS, SANS_BOLD, margin=34, row_height=22, header_size=8, body_size=9,
        header_fill=Color(0.92, 0.92, 0.92), header_text=INK, grid=True,
        meta_label=8, meta_value=9,
    )
    left, right, width = _edges(style["margin"])
    labels = labels_for(invoice)
    document.setFillColor(INK)
    document.setFont(SANS_BOLD, 13)
    document.drawString(left, PAGE_HEIGHT - 38, invoice["supplier_name"])
    document.setFont(SANS_BOLD, 12)
    document.drawRightString(right, PAGE_HEIGHT - 38, labels["document"])
    document.setFillColor(MUTED)
    document.setFont(SANS, 8)
    document.drawString(left, PAGE_HEIGHT - 52, " · ".join(_contact_lines(invoice)[:3]))
    y = _meta_row(document, invoice, left, width, PAGE_HEIGHT - 72, style)
    y = _parties(document, invoice, left, y - 12, style, column_width=250, size=8, gap=12)
    bottom = _table(document, invoice, invoice["lines"], left, width, y - 12, style)
    _close(document, invoice, left, right, bottom, 230, style, mode="rules")


def render_extended(document, invoice):
    style = _style(
        SANS, SANS_BOLD, margin=46, row_height=32, header_size=9, body_size=10,
        header_fill=Color(0.20, 0.24, 0.28), header_text=white, accent=Color(0.20, 0.24, 0.28),
        emphasize=True,
    )
    plan = invoice["page_plan"]
    by_number = {line["po_line_number"]: line for line in invoice["lines"]}
    _extended_page(
        document, invoice, [by_number[number] for number in plan["page1"]],
        style, plan["terms"], page_number=1,
    )
    document.showPage()
    _extended_page(
        document, invoice, [by_number[number] for number in plan["page2"]],
        style, plan["terms"], page_number=2,
    )


def _extended_page(document, invoice, lines, style, terms, page_number):
    left, right, width = _edges(style["margin"])
    if page_number == 1:
        y = _extended_identity(document, invoice, style, continued=True)
        if terms == "page1_beside_row":
            terms_width = 104
            table_width = width - terms_width - 14
            bottom = _table(document, invoice, lines, left, table_width, y - 28, style)
            _terms(document, invoice, left + table_width + 14, bottom + 4, terms_width, style)
            _continuation(document, invoice, style, bottom - 36)
            return
        bottom = _table(document, invoice, lines, left, width, y - 28, style)
        if terms == "page1_above_continuation":
            _rule(document, left, right, bottom - 16, 0.4, HAIRLINE)
            terms_bottom = _terms(document, invoice, left, bottom - 36, width, style)
            _continuation(document, invoice, style, terms_bottom - 16)
            return
        _continuation(document, invoice, style, bottom - 28)
        return

    y = _continuation_identity(document, invoice, style)
    bottom = _table(document, invoice, lines, left, width, y, style)
    if terms == "page2_beside_totals":
        _rule(document, left, right, bottom - 14, 0.4, HAIRLINE)
        _terms(document, invoice, left, bottom - 40, width - 260, style)
        _totals(document, invoice, right, bottom - 28, 246, style, mode="accent")
        return
    totals_bottom = _totals(document, invoice, right, bottom - 24, 260, style, mode="accent")
    if terms in {"page2_under_totals", "page2_footer"}:
        gap = 40 if terms == "page2_footer" else 18
        _rule(document, left, right, totals_bottom - 4, 0.4, HAIRLINE)
        _terms(document, invoice, left, totals_bottom - gap, width, style)


def _extended_identity(document, invoice, style, continued):
    left, right, width = _edges(style["margin"])
    labels = labels_for(invoice)
    document.setFillColor(style["accent"])
    document.rect(0, PAGE_HEIGHT - 6, PAGE_WIDTH, 6, stroke=0, fill=1)
    document.setFillColor(INK)
    _fit(document, invoice["supplier_name"], SANS_BOLD, 16, left, PAGE_HEIGHT - 34, width - 160)
    document.setFont(SANS_BOLD, 18)
    document.drawRightString(right, PAGE_HEIGHT - 32, labels["document"])
    if continued:
        document.setFillColor(MUTED)
        document.setFont(SANS, 8)
        document.drawRightString(right, PAGE_HEIGHT - 48, labels["page1"])
    y = _wrapped_lines(
        document, _contact_lines(invoice), SANS, 9, left, PAGE_HEIGHT - 56, 270, MUTED,
    )
    meta_top = y - 18
    buyer_height = 88
    _buyer_box(document, invoice, right - 210, meta_top + 10, 210, buyer_height, style)
    meta_bottom = _meta_stack(document, invoice, left, meta_top, style)
    return min(meta_bottom, meta_top + 10 - buyer_height) - 8


def _continuation_identity(document, invoice, style):
    left, right, _width = _edges(style["margin"])
    labels = labels_for(invoice)
    band_bottom = PAGE_HEIGHT - 86
    document.setFillColor(Color(0.94, 0.95, 0.96))
    document.rect(0, band_bottom, PAGE_WIDTH, 86, stroke=0, fill=1)
    document.setFillColor(style["accent"])
    document.rect(0, PAGE_HEIGHT - 6, PAGE_WIDTH, 6, stroke=0, fill=1)
    document.setFillColor(INK)
    document.setFont(SANS_BOLD, 13)
    document.drawString(left, PAGE_HEIGHT - 32, invoice["supplier_name"])
    document.setFont(SANS_BOLD, 14)
    document.drawRightString(right, PAGE_HEIGHT - 30, labels["document"])
    document.setFillColor(MUTED)
    document.setFont(SANS, 9)
    document.drawString(
        left,
        PAGE_HEIGHT - 50,
        f"{labels['number']}: {invoice['supplier_invoice_number']}",
    )
    document.drawString(
        left,
        PAGE_HEIGHT - 66,
        f"{labels['po']}: {invoice['purchase_order_id']}",
    )
    document.setFillColor(style["accent"])
    document.setFont(SANS_BOLD, 9)
    document.drawRightString(right, PAGE_HEIGHT - 52, labels["page2"])
    return band_bottom - 22


def _continuation(document, invoice, style, top):
    left, right, _width = _edges(style["margin"])
    labels = labels_for(invoice)
    height = 28
    if top - height < 28:
        raise InvoiceGenerationError("continuation band collides with the page edge")
    document.setFillColor(style["accent"])
    document.roundRect(left, top - height, right - left, height, 3, stroke=0, fill=1)
    document.setFillColor(white)
    document.setFont(SANS_BOLD, 9)
    document.drawString(left + 10, top - 18, labels["continued"])


def _style(
    font, bold, margin, row_height, header_size, body_size,
    header_fill=None, header_text=INK, accent=INK, grid=False, emphasize=False,
    meta_label=7, meta_value=8,
):
    return {
        "font": font,
        "bold": bold,
        "margin": margin,
        "row_height": row_height,
        "header_size": header_size,
        "body_size": body_size,
        "header_fill": header_fill,
        "header_text": header_text,
        "accent": accent,
        "grid": grid,
        "emphasize": emphasize,
        "meta_label": meta_label,
        "meta_value": meta_value,
    }


def _edges(margin):
    return margin, PAGE_WIDTH - margin, PAGE_WIDTH - (2 * margin)


def _initials(invoice):
    from scripts.invoice_pdf.stationery import SUPPLIERS
    return SUPPLIERS[invoice["supplier_name"]]["initials"]


def _contact_lines(invoice):
    return list(supplier_block(invoice["supplier_name"], invoice["language"]))[1:]


def _meta_values(invoice):
    labels = labels_for(invoice)
    return (
        (labels["number"], invoice["supplier_invoice_number"]),
        (labels["date"], invoice["date_text"]),
        (labels["po"], invoice["purchase_order_id"]),
        (labels["currency"], invoice["currency"]),
    )


def _meta_row(document, invoice, left, width, y, style):
    column = width / 4
    for index, (label, value) in enumerate(_meta_values(invoice)):
        x = left + (index * column)
        document.setFillColor(MUTED)
        document.setFont(style["font"], style["meta_label"])
        document.drawString(x, y, label)
        document.setFillColor(INK)
        document.setFont(style["bold"], style["meta_value"])
        document.drawString(x, y - style["meta_value"] - 3, value)
    return y - style["meta_value"] - 16


def _meta_stack(document, invoice, left, y, style):
    for label, value in _meta_values(invoice):
        document.setFillColor(MUTED)
        document.setFont(style["font"], 8)
        document.drawString(left, y, label)
        document.setFillColor(INK)
        document.setFont(style["bold"], 9)
        document.drawString(left + 130, y, value)
        y -= 14
    return y


def _parties(document, invoice, left, y, style, column_width, size=8, gap=12):
    labels = labels_for(invoice)
    left_bottom = _party(
        document, labels["from"], supplier_block(invoice["supplier_name"], invoice["language"]),
        left, y, column_width, style, size, gap,
    )
    right_bottom = _party(
        document, labels["bill_to"], buyer_block(invoice["language"]),
        left + column_width + 24, y, column_width, style, size, gap,
    )
    return min(left_bottom, right_bottom)


def _party(document, title, lines, x, y, width, style, size, gap):
    document.setFillColor(MUTED)
    document.setFont(style["bold"], style["header_size"])
    document.drawString(x, y, title.upper())
    y -= gap
    document.setFillColor(INK)
    document.setFont(style["bold"], size + 1)
    document.drawString(x, y, lines[0])
    y -= gap
    document.setFillColor(MUTED)
    document.setFont(style["font"], size)
    for line in lines[1:]:
        for wrapped in _wrap(line, style["font"], size, width):
            document.drawString(x, y, wrapped)
            y -= gap - 1
    return y


def _buyer_box(document, invoice, x, y, width, height, style):
    labels = labels_for(invoice)
    document.setFillColor(Color(0.95, 0.95, 0.95))
    document.rect(x, y - height, width, height, stroke=0, fill=1)
    document.setStrokeColor(RULE)
    document.setLineWidth(0.4)
    document.rect(x, y - height, width, height, stroke=1, fill=0)
    _party(
        document, labels["bill_to"], buyer_block(invoice["language"]),
        x + 8, y - 14, width - 16, style, 8, 11,
    )


def _table(document, invoice, lines, left, width, top, style):
    labels = labels_for(invoice)
    columns = _column_widths(width, invoice["language"])
    row_height = style["row_height"]
    header_bottom = top - row_height
    if style["header_fill"] is not None:
        document.setFillColor(style["header_fill"])
        document.rect(left, header_bottom, width, row_height, stroke=0, fill=1)
    document.setFillColor(style["header_text"])
    document.setFont(style["bold"], style["header_size"])
    _table_cells(
        document, labels["columns"], columns, left,
        _row_baseline(header_bottom, row_height, style["header_size"]),
        labels["numeric"], style["bold"], style["header_size"], style["header_text"],
    )
    cursor = header_bottom
    for line in lines:
        cursor -= row_height
        if style["grid"]:
            document.setFillColor(white)
            document.rect(left, cursor, width, row_height, stroke=0, fill=1)
        description = line["description"]
        if pdfmetrics.stringWidth(description, style["font"], style["body_size"]) > columns[2] - 8:
            raise InvoiceGenerationError("product description does not fit its column")
        values = (
            str(line["po_line_number"]),
            line["sku"],
            description,
            format_quantity(line["quantity"]),
            format_amount(line["unit_price"], invoice["language"]),
            format_amount(line["net_amount"], invoice["language"]),
        )
        _table_cells(
            document, values, columns, left,
            _row_baseline(cursor, row_height, style["body_size"]),
            labels["numeric"], style["font"], style["body_size"], INK,
        )
        if not style["grid"]:
            _rule(document, left, left + width, cursor, 0.3, HAIRLINE)
    if style["grid"]:
        document.setStrokeColor(Color(0.55, 0.55, 0.55))
        document.setLineWidth(0.4)
        document.rect(left, cursor, width, top - cursor, stroke=1, fill=0)
        x = left
        for column in columns[:-1]:
            x += column
            document.line(x, cursor, x, top)
    elif style["header_fill"] is None:
        _rule(document, left, left + width, top, 0.4, INK)
    return cursor


def _table_cells(document, values, columns, left, baseline, numeric, font, size, color):
    document.setFillColor(color)
    document.setFont(font, size)
    x = left
    for value, column, is_numeric in zip(values, columns, numeric):
        shown = _fit_text(str(value), font, size, column - 8)
        if is_numeric:
            document.drawRightString(x + column - 4, baseline, shown)
        else:
            document.drawString(x + 4, baseline, shown)
        x += column


def _column_widths(width, language):
    if language == "fr":
        fixed = (38, 62, 42, 96, 78)
    else:
        fixed = (36, 64, 40, 78, 72)
    description = width - sum(fixed)
    if description < 70:
        raise InvoiceGenerationError("product table is too narrow for the description")
    return (fixed[0], fixed[1], description, fixed[2], fixed[3], fixed[4])


def _row_baseline(bottom, row_height, size):
    return bottom + (row_height - size) / 2


def _close(document, invoice, left, right, table_bottom, totals_width, style, mode):
    totals_bottom = _totals(
        document, invoice, right, table_bottom - 24, totals_width, style, mode,
    )
    _rule(document, left, right, totals_bottom - 2, 0.4, HAIRLINE)
    _terms(document, invoice, left, totals_bottom - 24, right - left, style)


def _totals(document, invoice, right, baseline, width, style, mode):
    rows = (
        ("net", False),
        ("vat", False),
        ("gross", True),
    )
    y = baseline
    for kind, emphasize in rows:
        label = total_label(kind, invoice)
        value = format_amount(invoice[{"net": "net_amount", "vat": "vat_amount", "gross": "gross_amount"}[kind]], invoice["language"])
        if emphasize and mode == "accent":
            document.setFillColor(style["accent"])
            document.roundRect(right - width, y - 5, width, 18, 2, stroke=0, fill=1)
            document.setFillColor(white)
        elif emphasize and mode == "rules":
            document.setStrokeColor(INK)
            document.setLineWidth(0.8)
            document.line(right - width, y + 12, right, y + 12)
            document.line(right - width, y - 4, right, y - 4)
            document.setFillColor(INK)
        else:
            document.setFillColor(INK)
        document.setFont(style["bold"] if emphasize else style["font"], 8 if mode == "rules" else 9)
        document.drawString(right - width + 6, y, _fit_text(label, style["bold"] if emphasize else style["font"], 9, width - 70))
        document.drawRightString(right - 6, y, value)
        y -= 16 if mode == "rules" else 18
    return y


def _terms(document, invoice, left, bottom, width, style):
    labels = labels_for(invoice)
    title_size = 8
    body_size = 9
    document.setFillColor(MUTED)
    document.setFont(style["bold"], title_size)
    document.drawString(left, bottom + 13, labels["terms_title"].upper())
    document.setFillColor(INK)
    document.setFont(style["font"], body_size)
    y = bottom
    for line in _wrap(labels["terms"], style["font"], body_size, width):
        document.drawString(left, y, line)
        y -= 12
    return y


def _wrapped_lines(document, lines, font, size, x, y, width, color):
    document.setFillColor(color)
    document.setFont(font, size)
    for line in lines:
        for wrapped in _wrap(line, font, size, width):
            document.drawString(x, y, wrapped)
            y -= size + 3
    return y


def _centered_lines(document, lines, font, size, y, color):
    document.setFillColor(color)
    document.setFont(font, size)
    for line in lines:
        document.drawCentredString(PAGE_WIDTH / 2, y, line)
        y -= size + 3
    return y


def _rule(document, left, right, y, weight, color):
    document.setStrokeColor(color)
    document.setLineWidth(weight)
    document.line(left, y, right, y)


def _fit(document, text, font, size, x, y, max_width):
    while size > 9 and pdfmetrics.stringWidth(text, font, size) > max_width:
        size -= 0.5
    document.setFont(font, size)
    document.drawString(x, y, text)


def _fit_text(text, font, size, max_width):
    if pdfmetrics.stringWidth(text, font, size) <= max_width:
        return text
    trimmed = text
    while trimmed and pdfmetrics.stringWidth(trimmed + "...", font, size) > max_width:
        trimmed = trimmed[:-1]
    return trimmed + "..."


def _wrap(text, font, size, width):
    words = text.split()
    lines = []
    current = ""
    for word in words:
        trial = word if not current else f"{current} {word}"
        if pdfmetrics.stringWidth(trial, font, size) <= width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines

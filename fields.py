"""Turn loose OCR lines into one typed invoice, using labels and positions."""
import math
import re
from datetime import date, datetime
from decimal import Decimal
from statistics import median

from pydantic import BaseModel


AMOUNT = r"\d[\d,]*\.\d\d\b"
DATE = r"\d{1,4}[-/. ]+\w{1,9}[-/. ]+\d{1,4}"


class Item(BaseModel):
    name: str | None = None
    quantity: Decimal | None = None
    rate: Decimal | None = None
    amount: Decimal | None = None


class Invoice(BaseModel):
    vendor: str | None = None
    vendor_gstin: str | None = None
    number: str | None = None
    invoice_date: date | None = None
    buyer: str | None = None
    buyer_gstin: str | None = None
    supply_state: str | None = None
    items: list[Item] = []
    taxable: Decimal | None = None
    cgst: Decimal | None = None
    sgst: Decimal | None = None
    igst: Decimal | None = None
    total: Decimal | None = None
    bank_account: str | None = None
    ifsc: str | None = None


class Source(BaseModel):
    """Where on the page a field came from."""
    text: str
    confidence: float
    box: list[int]


class Word:
    """One OCR line, with its position measured as if the page were level."""

    def __init__(self, line, tilt):
        cos, sin = math.cos(-tilt), math.sin(-tilt)
        corners = [(x * cos - y * sin, x * sin + y * cos) for x, y in line["corners"]]
        self.left, self.right = min(x for x, _ in corners), max(x for x, _ in corners)
        self.y = sum(y for _, y in corners) / 4
        self.height = math.dist(corners[0], corners[3])
        self.text = line["text"].strip()
        self.source = Source(**{k: line[k] for k in ("text", "confidence", "box")})


def level(lines):
    """Words in reading order, with a tilted photo's slope removed."""
    slopes = []
    for line in lines:
        (x1, y1), (x2, y2) = line["corners"][:2]
        if x2 - x1 > 60:  # short words give a noisy slope
            slopes.append(math.atan2(y2 - y1, x2 - x1))
    tilt = median(slopes) if slopes else 0
    return sorted((Word(line, tilt) for line in lines), key=lambda w: (w.y, w.left))


def parse_amount(text):
    """'₹1,260.00' -> 1260.00. A few leading non-digits are dropped: ₹ (often read as another symbol), Rs. or INR."""
    match = re.fullmatch(r"[^\d]{0,4}(\d[\d,. ]*)", text.strip())
    if not match:
        return None
    digits = re.sub(r"[, ]", ".", match[1]).strip(".").split(".")
    if len(digits) > 1 and len(digits[-1]) == 2:  # the last group is paise
        return Decimal("".join(digits[:-1]) + "." + digits[-1])
    return Decimal("".join(digits))


def parse_quantity(text):
    """'40 pcs' -> 40."""
    return parse_amount(re.sub(r"\s*[A-Za-z]+\.?$", "", text))


def parse_date(text):
    text = re.sub(r"[-/. ]+", " ", text.strip())
    for style in ("%d %b %Y", "%d %B %Y", "%d %m %Y", "%Y %m %d"):
        try:
            return datetime.strptime(text, style).date()
        except ValueError:
            pass
    return None


def parse_account(text):
    match = re.search(r"\d[\d \-]{7,}\d", text)
    digits = match and re.sub(r"\D", "", match[0])
    return digits if digits and 9 <= len(digits) <= 18 else None


def parse_ifsc(text):
    match = re.search(r"\b([A-Z]{4})[0O]([A-Z0-9]{6})\b", text.upper())  # the fifth character is always a zero
    return match and f"{match[1]}0{match[2]}"


def beside(words, label):
    """The nearest word to the right of a label, on the same row."""
    row = [w for w in words if w is not label and w.left > label.left and abs(w.y - label.y) < 0.6 * label.height]
    return min(row, key=lambda w: w.left, default=None)


def labelled(words, pattern):
    """Find a label and return (value text, word holding the value)."""
    for word in words:
        match = re.match(pattern, word.text, re.IGNORECASE)
        if match:
            rest = word.text[match.end():].strip(" :.-")
            if rest:
                return rest, word
            value = beside(words, word)
            if value:
                return value.text, value
    return None, None


def extract(lines):
    """Return the invoice, and the Source of each field found, keyed like 'total' or 'items.0.rate'."""
    words, sources = level(lines), {}

    def keep(field, value, word):
        if value is not None and word is not None:
            sources[field] = word.source
        return value

    invoice = Invoice()
    end = float("inf")
    bill_to = next((w for w in words if re.match(r"(bill(ed)?|sold) to|buyer", w.text, re.IGNORECASE)), None)
    split = bill_to.y if bill_to else end

    titles = [w for w in words if w.y < split and not re.search(r"invoice|gst|^(no|date)\b", w.text, re.IGNORECASE)]
    vendor = max(titles, key=lambda w: w.height, default=None)
    if vendor:
        invoice.vendor = keep("vendor", vendor.text, vendor)
    if bill_to:
        below = [w for w in words if w.y > split + 0.5 * bill_to.height and abs(w.left - bill_to.left) < 3 * bill_to.height]
        if below:
            invoice.buyer = keep("buyer", below[0].text, below[0])

    for word in words:
        match = re.search(r"GST\s*IN\W*(\w{13,17})$", word.text, re.IGNORECASE)
        field = "vendor_gstin" if word.y < split else "buyer_gstin"
        if match and getattr(invoice, field) is None:
            setattr(invoice, field, keep(field, match[1], word))

    invoice.number = keep("number", *labelled(words, r"(tax )?(invoice|bill) (no|number)\b|(invoice|bill) ?#|no\b"))
    text, word = labelled(words, r"(invoice )?date(d)?\b")
    if text:
        invoice.invoice_date = keep("invoice_date", parse_date(text), word)
    for word in words:
        match = re.search(r"place of supply.*\((\d\d)\)", word.text, re.IGNORECASE)
        if match:
            invoice.supply_state = keep("supply_state", match[1], word)

    text, word = labelled(words, r"(bank )?(a/?c|acc(oun)?t)\.? ?(no|number)\b")
    if text:
        invoice.bank_account = parse_account(text)
        sources["bank_account"] = word.source  # kept even if unreadable, so the check knows one is printed
    text, word = labelled(words, r"ifsc( code)?\b")
    if text:
        invoice.ifsc = keep("ifsc", parse_ifsc(text), word)

    # Item table: everything between the column headings and the first total
    columns = {}
    for field, pattern in (("quantity", r"(qty|quantity)\b"), ("rate", r"(unit )?(rate|price)\b"), ("amount", r"amount\b")):
        columns[field] = next((w for w in words if re.match(pattern, w.text, re.IGNORECASE)), None)
    taxable_label = r"taxable (amount|value)|sub ?total"
    table_end = min((w.y for w in words if re.match(taxable_label, w.text, re.IGNORECASE)), default=end)
    if all(columns.values()):
        top = max(c.y + 0.6 * c.height for c in columns.values())
        body = [w for w in words if top < w.y < table_end - 0.5 * w.height]
        rows = []
        for word in body:
            if rows and word.y - rows[-1][0].y < 0.8 * word.height:
                rows[-1].append(word)
            else:
                rows.append([word])
        for row in rows:
            item, places = Item(), {}
            for word in row:
                def gap(column):
                    return min(abs(word.right - column.right), abs(word.left - column.left))
                field = min(columns, key=lambda f: gap(columns[f]))
                if word.right < columns["quantity"].left and parse_amount(word.text) is None:
                    item.name, places["name"] = word.text, word
                elif gap(columns[field]) < 3 * word.height:
                    setattr(item, field, (parse_quantity if field == "quantity" else parse_amount)(word.text))
                    places[field] = word
            for field, word in places.items():
                keep(f"items.{len(invoice.items)}.{field}", getattr(item, field), word)
            if places:
                invoice.items.append(item)

    for field, pattern in (("taxable", taxable_label), ("cgst", r"cgst"), ("sgst", r"sgst"), ("igst", r"[i1l]gst"), ("total", r"(grand )?total")):
        text, word = labelled([w for w in words if w.y >= table_end - 0.5 * w.height], pattern + r"(\W*\d+(\.\d+)?\W*%)?")
        if text:
            setattr(invoice, field, keep(field, parse_amount(text), word))
    return invoice, sources

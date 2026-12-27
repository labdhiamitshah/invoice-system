"""Decide whether an invoice can be approved without a person. No AI here, only rules."""
import re
from decimal import Decimal
from itertools import product

from pydantic import BaseModel

from fields import Invoice

ROUNDING = Decimal("1.00")  # invoices are often rounded to the nearest rupee
MIN_CONFIDENCE = 0.95
# These have no sum or check digit to prove them, so OCR confidence is all we have.
UNPROVEN = ("vendor", "number", "invoice_date", "buyer")
CODE = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
NAMES = {"vendor_gstin": "vendor GSTIN", "number": "invoice number", "invoice_date": "invoice date", "buyer_gstin": "buyer GSTIN",
         "supply_state": "place of supply", "taxable": "taxable amount"}


class Check(BaseModel):
    name: str
    passed: bool
    problem: str | None = None
    suggestions: dict[str, str] = {}  # field -> likely value, for a person to confirm


def result(name, problems, suggestions=None):
    return Check(name=name, passed=not problems, problem=". ".join(problems) or None, suggestions=(suggestions or {}) if problems else {})


def money(value):
    return f"₹{value:,.2f}"


def close(a, b):
    return abs(a - b) <= ROUNDING


def readings(value):
    """The value as read, then without its first digit, because OCR can read ₹ as a 7, 2 or 1."""
    options = [value]
    shorter = str(value)[1:]
    if re.match(r"[1-9]", shorter):
        options.append(Decimal(shorter))
    return options


def repair(values, fits):
    """If exactly one re-reading of the values makes the sum work, return it."""
    works = [option for option in product(*map(readings, values)) if fits(*option)]
    return works[0] if len(works) == 1 else None


def valid_gstin(gstin):
    if not re.fullmatch(r"\d{2}[A-Z]{5}\d{4}[A-Z][A-Z0-9]Z[A-Z0-9]", gstin):
        return False
    total = 0
    for i, char in enumerate(gstin[:14]):
        n = CODE.index(char) * (1 + i % 2)
        total += n // 36 + n % 36
    return CODE[-total % 36] == gstin[14]


def suggest_gstin(gstin):
    """Swap look-alikes where the format demands a letter or digit, and accept only if the check digit agrees."""
    if len(gstin) != 15:
        return None
    to_digit, to_letter = str.maketrans("OIZSBG", "012586"), str.maketrans("012586", "OIZSBG")
    g = gstin.upper()
    fixed = g[:2].translate(to_digit) + g[2:7].translate(to_letter) + g[7:11].translate(to_digit) + g[11].translate(to_letter) + g[12] + "Z" + g[14]
    return fixed if valid_gstin(fixed) else None


def check(invoice: Invoice, sources, duplicate_of=None, confirmed=(), note=None):
    """Run every check. `confirmed` holds fields a person has already corrected; `note` says why a person must look anyway."""
    items = item_sums(invoice)
    return [
        all_read(invoice),
        confident(sources, confirmed),
        gstins(invoice),
        items,
        total_sum(invoice, items.suggestions.get("taxable")),
        tax_type(invoice),
        result("Not a duplicate", [f"Same vendor and invoice number as invoice {duplicate_of}"] if duplicate_of else []),
        result("Layout is familiar", [note] if note else []),
    ]


def all_read(inv):
    needed = ("vendor", "vendor_gstin", "number", "invoice_date", "buyer", "buyer_gstin", "taxable", "total")
    missing = [NAMES.get(f, f) for f in needed if getattr(inv, f) in (None, "")]
    if inv.igst is None and (inv.cgst is None or inv.sgst is None):
        missing.append("tax")
    if not inv.items:
        missing.append("items")
    for i, item in enumerate(inv.items, 1):
        missing += [f"item {i} {f}" for f, v in item if v in (None, "")]
    return result("Every field was read", ["Could not read: " + ", ".join(missing)] if missing else [])


def confident(sources, confirmed):
    doubtful = [f for f in UNPROVEN if f not in confirmed and f in sources and sources[f].confidence < MIN_CONFIDENCE]
    return result("Text is clear", [f"Check the {NAMES.get(f, f)}: OCR was only {sources[f].confidence:.0%} sure" for f in doubtful])


def gstins(inv):
    problems, suggestions = [], {}
    for field in ("vendor_gstin", "buyer_gstin"):
        value = getattr(inv, field)
        if value and not valid_gstin(value):
            problems.append(f"The {NAMES[field]} is not valid")
            if better := suggest_gstin(value):
                suggestions[field] = better
    return result("GSTINs are valid", problems, suggestions)


def item_sums(inv):
    problems, suggestions, amounts, unsure = [], {}, [], False
    for i, item in enumerate(inv.items):
        if None in (item.quantity, item.rate, item.amount):
            return result("Items add up", ["An item is missing a number"])
        amounts.append(item.amount)
        if not close(item.quantity * item.rate, item.amount):
            problems.append(f"Item {i + 1}: {item.quantity} × {money(item.rate)} is not {money(item.amount)}")
            fix = repair((item.rate, item.amount), lambda rate, amount: close(item.quantity * rate, amount))
            if not fix:
                unsure = True
            else:
                amounts[-1] = fix[1]
                for field, old, new in zip(("rate", "amount"), (item.rate, item.amount), fix):
                    if old != new:
                        suggestions[f"items.{i}.{field}"] = str(new)
    if inv.taxable is None or not amounts:
        return result("Items add up", problems + ["Items or taxable amount missing"], suggestions)
    if not close(sum(amounts), inv.taxable):
        problems.append(f"Items add up to {money(sum(amounts))}, but the taxable amount says {money(inv.taxable)}")
        fix = repair((inv.taxable,), lambda taxable: close(sum(amounts), taxable))
        if fix and not unsure:
            suggestions["taxable"] = str(fix[0])
    return result("Items add up", problems, suggestions)


def total_sum(inv, better_taxable=None):
    """Uses the taxable amount the items point to, when that differs from what was read."""
    if better_taxable:
        inv = inv.model_copy(update={"taxable": Decimal(better_taxable)})
    parts = {f: getattr(inv, f) for f in ("taxable", "cgst", "sgst", "igst", "total") if getattr(inv, f) is not None}
    if not {"taxable", "total"} <= parts.keys():
        return result("Tax and total add up", ["Taxable amount or total missing"])
    fits = lambda *values: close(sum(values[:-1]), values[-1])
    values = tuple(parts.values())
    if fits(*values):
        return result("Tax and total add up", [])
    fix = repair(values, fits) or ()
    return result("Tax and total add up", [f"Total should be {money(sum(values[:-1]))}, but it says {money(inv.total)}"],
                  {f: str(new) for f, old, new in zip(parts, values, fix) if old != new})


def tax_type(inv):
    seller = (inv.vendor_gstin or "")[:2]
    supply = inv.supply_state or (inv.buyer_gstin or "")[:2]
    if not seller or not supply:
        return result("Tax type fits the states", ["Vendor or supply state missing"])
    if seller == supply and inv.igst:
        return result("Tax type fits the states", ["A sale within one state should use CGST and SGST, not IGST"])
    if seller != supply and (inv.cgst or inv.sgst):
        return result("Tax type fits the states", ["A sale between states should use IGST, not CGST and SGST"])
    return result("Tax type fits the states", [])

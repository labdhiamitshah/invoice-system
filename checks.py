"""Decide whether an invoice can be approved without a person. No AI here, only rules."""
import re
from decimal import Decimal
from itertools import product
from typing import Literal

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
    level: Literal["ask", "problem", "alarm"] = "problem"  # ask: just needs a look. alarm: may be fraud
    fields: list[str] = []  # what to highlight on the page
    note: str | None = None  # what a passed check found


def result(name, problems, suggestions=None, **more):
    return Check(name=name, passed=not problems, problem=". ".join(problems) or None, suggestions=(suggestions or {}) if problems else {}, **more)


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


def check(invoice: Invoice, sources, duplicate_of=None, confirmed=(), note=None, trusted=(), qr=None):
    """Run every check. `confirmed` holds fields a person has already corrected; `note` says why a person must look anyway.

    `trusted` lists the bank accounts on this vendor's approved invoices, newest first. `qr` is its signed QR code.
    """
    items = item_sums(invoice)
    return [
        bank_account(invoice, sources, trusted),
        signed_qr(invoice, qr),
        all_read(invoice),
        confident(sources, confirmed),
        gstins(invoice),
        items,
        total_sum(invoice, items.suggestions.get("taxable")),
        tax_type(invoice),
        result("Not a duplicate", [f"Same vendor and invoice number as invoice {duplicate_of}"] if duplicate_of else []),
        result("Layout is familiar", [note] if note else [], level="ask"),
    ]


def bank_account(inv, sources, trusted):
    name, fields = "Bank account is known", ["bank_account", "ifsc"]
    if not inv.bank_account:
        if inv.ifsc or "bank_account" in sources:
            return result(name, ["The bank account could not be read"], fields=fields)
        return result(name, [], note="No bank account is printed")
    ending = inv.bank_account[-4:]
    if not trusted:
        return result(name, [f"First bank account seen for this vendor, ending in {ending}. Confirm it with them before approving"], fields=fields, level="ask")
    call = "Call the vendor on a number you already have, not one from this invoice"
    same = [t for t in trusted if t["account"] == inv.bank_account]
    if not same:
        times = trusted[0]["invoices"]
        past = f"{times} approved {'invoice' if times == 1 else 'invoices'}"
        return result(name, [f"This vendor's account ended in {trusted[0]['account'][-4:]} on {past}. This one ends in {ending}. {call}"], fields=fields, level="alarm")
    codes = {t["ifsc"] for t in same if t["ifsc"]}
    if inv.ifsc and codes and inv.ifsc not in codes:
        return result(name, [f"The account number is known, but its IFSC changed from {codes.pop()} to {inv.ifsc}. {call}"], fields=["ifsc"], level="alarm")
    times = sum(t["invoices"] for t in same)
    return result(name, [], note=f"Same account as {times} approved {'invoice' if times == 1 else 'invoices'}")


def signed_qr(inv, qr):
    name = "Matches its signed QR code"
    if qr is None:
        return result(name, [], note="No government QR code was found")
    if qr.signature == "invalid":
        return result(name, ["The QR code's signature is not genuine"], level="alarm")
    same = {
        "vendor_gstin": lambda a, b: a.upper() == b.upper(),
        "buyer_gstin": lambda a, b: a.upper() == b.upper(),
        "number": lambda a, b: a.upper() == b.upper(),
        "invoice_date": lambda a, b: a == b,
        "total": close,
    }
    show = lambda value: money(value) if isinstance(value, Decimal) else f"{value:%d %b %Y}" if hasattr(value, "year") else value
    differ = [f for f, matches in same.items() if getattr(inv, f) is not None and not matches(getattr(inv, f), getattr(qr, f))]
    if differ:
        problems = [f"The {NAMES.get(f, f)} here is {show(getattr(inv, f))}, but the QR code says {show(getattr(qr, f))}" for f in differ]
        return result(name, problems + ["If the page really shows this, it may have been altered"], fields=differ, level="alarm")
    compared = sum(getattr(inv, f) is not None for f in same)
    signature = "The signature is valid" if qr.signature == "valid" else "The signature itself was not checked"
    return result(name, [], note=f"{compared} values match. {signature}")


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

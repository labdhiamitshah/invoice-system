from decimal import Decimal

import pytest

from checks import check, repair, suggest_gstin, valid_gstin
from fields import extract, parse_amount, parse_date


def failed(lines, **kw):
    return {c.name: c for c in check(*extract(lines), **kw) if not c.passed}


@pytest.mark.parametrize("text, value", [
    ("₹1,260.00", "1260.00"), ("€16,520.00", "16520.00"), ("Rs. 1,00,000.50", "100000.50"), ("3.150.00", "3150.00"),
    ("40", "40"), ("1,200", "1200"), ("Total", None), ("4O.00", None),
])
def test_parse_amount(text, value):
    assert parse_amount(text) == (value and Decimal(value))


def test_parse_date():
    assert str(parse_date("04 Dec 2026")) == str(parse_date("04/12/2026")) == "2026-12-04"
    assert parse_date("31 Feb 2026") is None


def test_gstin():
    assert valid_gstin("27AAPFU0939F1ZV") and not valid_gstin("27AAPFU0939F1ZX") and not valid_gstin("")
    assert suggest_gstin("27AAAAA0000A122") == "27AAAAA0000A1Z2"
    assert suggest_gstin("27AAAAAo000A1Za") is None  # the check digit itself was misread


def test_repair_needs_exactly_one_answer():
    assert repair((Decimal("7800.00"),), lambda x: x == 800) == (Decimal("800.00"),)
    assert repair((Decimal("7800.00"),), lambda x: True) is None


def test_clean_invoice_passes(lines):
    invoice, sources = extract(lines("1_clean"))
    assert [i.name for i in invoice.items] == ["A4 paper (ream)", "Printer toner", "Box files"]
    assert not failed(lines("1_clean")) and "items.2.rate" in sources


def test_large_photo_reads_the_same(lines):
    assert extract(lines("1_clean__large_photo"))[0] == extract(lines("1_clean"))[0]


def test_misread_rupee_is_suggested_not_applied(lines):
    problems = failed(lines("2_wrong_total"))
    assert problems["Items add up"].suggestions == {"items.1.rate": "800.00", "taxable": "17500.00"}
    assert "Total should be ₹20,650.00, but it says ₹26,050.00" in problems["Tax and total add up"].problem
    assert extract(lines("2_wrong_total"))[0].items[1].rate == 7800


def test_no_suggestion_built_on_a_broken_item(lines):
    assert failed(lines("2_wrong_total__blurry"))["Items add up"].suggestions == {}


def test_other_problems(lines):
    assert failed(lines("3_bad_photo"))["GSTINs are valid"].suggestions == {"buyer_gstin": "27AAAAA0000A1Z2"}
    assert list(failed(lines("5_wrong_tax_type"))) == ["Tax type fits the states"]
    assert list(failed(lines("4_duplicate"), duplicate_of=1)) == ["Not a duplicate"]


def test_unclear_date_needs_a_person(lines):
    unclear = lines("1_clean")
    next(l for l in unclear if l["text"].startswith("Date"))["confidence"] = 0.6
    assert list(failed(unclear)) == ["Text is clear"]
    assert not failed(unclear, confirmed={"invoice_date"})


def test_blank_page():
    assert "Every field was read" in failed([])

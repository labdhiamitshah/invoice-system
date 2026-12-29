import json

import httpx
import pytest

import llm
from checks import check

ANSWER = {
    "vendor": 1, "vendor_gstin": 3, "number": 7, "invoice_date": 6, "buyer": 9, "buyer_gstin": 11,
    "items": [{"name": 22, "quantity": 24, "rate": 20, "amount": 23}, {"name": 26, "quantity": 28, "rate": 29, "amount": 32}],
    "taxable": None, "cgst": None, "sgst": None, "igst": 33, "total": 36, "bank_account": None, "ifsc": None,
}


@pytest.fixture
def reply(monkeypatch):
    """Stand in for OpenRouter. Returns the list of requests made."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")

    def reply(status=200, content=None):
        calls = []

        def post(url, **kw):
            calls.append(kw["json"])
            return httpx.Response(status, json={"choices": [{"message": {"content": content}}]}, request=httpx.Request("POST", url))

        monkeypatch.setattr(llm.httpx, "post", post)
        return calls
    return reply


def test_new_layout(lines, reply):
    calls = reply(content=json.dumps(ANSWER))
    invoice, sources = llm.find_fields(lines("6_new_layout"))
    assert (invoice.number, str(invoice.invoice_date), invoice.vendor_gstin) == ("KH/2026/311", "2026-12-14", "30FFFFF0000F1Z6")
    assert [i.quantity for i in invoice.items] == [40, 10] and invoice.taxable == 4200 and invoice.total == 4956
    assert sources["items.0.rate"].text == "75.00"
    assert all(c.passed for c in check(invoice, sources))
    assert len(calls) == 1 and all(m.endswith(":free") for m in calls[0]["models"])


def test_pointing_at_a_label_uses_the_amount_beside_it(lines, reply):
    reply(content=json.dumps(ANSWER | {"igst": 34, "total": 35}))
    invoice, sources = llm.find_fields(lines("6_new_layout"))
    assert (invoice.igst, invoice.total) == (756, 4956) and sources["igst"].text == "756.00"


def test_wrong_pointers_are_caught(lines, reply):
    reply(content=json.dumps(ANSWER | {"total": 32, "number": 999, "vendor_gstin": 1}))
    invoice, sources = llm.find_fields(lines("6_new_layout"))
    assert invoice.number is None and invoice.vendor_gstin is None
    failed = {c.name for c in check(invoice, sources) if not c.passed}
    assert {"Every field was read", "Tax and total add up"} <= failed


@pytest.mark.parametrize("status, content", [(429, None), (401, None), (503, None), (200, "sorry"), (200, None), (200, '{"vendor": "Konkan"}')])
def test_failure_costs_one_request(lines, reply, status, content):
    calls = reply(status, content)
    with pytest.raises(llm.Unavailable):
        llm.find_fields(lines("6_new_layout"))
    assert len(calls) == 1


def test_no_key(lines, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(llm.Unavailable, match="no API key"):
        llm.find_fields(lines("6_new_layout"))


def test_labels_are_removed():
    assert llm.number("Invoice No: PP/781") == "PP/781" and llm.number("NOS-2093") == "NOS-2093"
    assert llm.last_amount("Total Rs. 4,956.00") == 4956 and llm.last_amount("IGST 18% ₹3,150.00") == 3150
    assert str(llm.invoice_date("Dated: 14-Dec-2026")) == "2026-12-14"

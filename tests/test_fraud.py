import json
from datetime import date

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from PIL import Image

import qr
from checks import check
from conftest import ROOT
from fields import extract, parse_account, parse_ifsc
from test_api import client, database, send  # noqa: F401 -- shared fixtures


def bank_check(record):
    return next(c for c in record["checks"] if c["name"] == "Bank account is known")


def approve(client, id, **more):
    return client.post(f"/api/invoices/{id}/decision", json={"status": "approved", **more})


def test_changed_account_is_stopped(client, send):
    first = send("7_first_bank_account")
    assert first["status"] == "needs_review" and bank_check(first)["level"] == "ask"
    assert approve(client, 1).status_code == 200
    assert send("8_same_bank_account")["status"] == "approved"

    changed = send("9_changed_bank_account")
    assert changed["status"] == "needs_review" and bank_check(changed)["level"] == "alarm"
    assert "ended in 4821 on 2 approved invoices. This one ends in 9077" in bank_check(changed)["problem"]
    assert approve(client, 3).status_code == 409
    done = approve(client, 3, vendor_confirmed=True).json()
    assert done["history"][-1]["new_value"] == "Confirmed with the vendor"


def test_waiting_invoice_learns_from_a_later_approval(client, send):
    send("9_changed_bank_account")  # the fraud arrives first, so there is nothing to compare it with
    send("7_first_bank_account")
    approve(client, 2)
    assert bank_check(client.get("/api/invoices/1").json())["level"] == "alarm"
    assert approve(client, 1).status_code == 409


def test_rejected_account_is_never_trusted(client, send):
    send("9_changed_bank_account")
    client.post("/api/invoices/1/decision", json={"status": "rejected"})
    assert bank_check(send("7_first_bank_account"))["level"] == "ask"


def test_account_edges(lines):
    invoice, sources = extract(lines("7_first_bank_account"))
    known = [{"account": invoice.bank_account, "ifsc": "OTHR0000001", "invoices": 1}]
    assert "IFSC changed" in check(invoice, sources, trusted=known)[0].problem
    invoice.bank_account = None
    assert not check(invoice, sources, trusted=known)[0].passed  # printed but unreadable
    assert check(*extract(lines("1_clean")), trusted=known)[0].passed  # none printed
    assert parse_account("A/c No: 5020 0012 344821") == "50200012344821" and parse_account("12345") is None
    assert parse_ifsc("IFSC: DEMOO001234") == "DEMO0001234"


@pytest.mark.parametrize("name, differs", [("7_first_bank_account", []), ("9_changed_bank_account", []), ("10_altered_amount", ["total"])])
def test_qr_against_page(lines, name, differs):
    code = qr.find_qr(Image.open(ROOT / "samples" / f"{name}.png"))
    result = check(*extract(lines(name)), qr=code)[1]
    assert code.signature == "unchecked" and result.fields == differs and result.passed == (not differs)


def test_signature(monkeypatch, tmp_path):
    good, other = (rsa.generate_private_key(65537, 2048) for _ in range(2))
    file = tmp_path / "key.pem"
    file.write_bytes(good.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    monkeypatch.setenv("EINVOICE_PUBLIC_KEY_FILE", str(file))
    data = {"SellerGstin": "A", "BuyerGstin": "B", "DocNo": "1", "DocDt": "14/12/2026", "TotInvVal": 99.5}
    make = lambda key: jwt.encode({"data": json.dumps(data)}, key, "RS256")
    assert qr.parse(make(good)).signature == "valid" and qr.parse(make(good)).invoice_date == date(2026, 12, 14)
    assert qr.parse(make(other)).signature == "invalid"
    assert qr.parse(jwt.encode({"data": json.dumps(data)}, "x" * 32, "HS256")).signature == "invalid"


@pytest.mark.parametrize("text", ["upi://pay?pa=shop@bank", "hello", "a.b.c", jwt.encode({"x": 1}, "k" * 32), jwt.encode({"data": "[]"}, "k" * 32)])
def test_other_qr_codes_are_ignored(text):
    assert qr.parse(text) is None

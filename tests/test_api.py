from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

import pixeltable_pgserver
import pytest
from fastapi.testclient import TestClient
from PIL import Image

import app as api
import db


@pytest.fixture(scope="module")
def database(tmp_path_factory):
    server = pixeltable_pgserver.get_server(tmp_path_factory.mktemp("pg"), cleanup_mode="delete")
    yield server.get_uri()
    server.cleanup()


@pytest.fixture
def client(database, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", database)
    monkeypatch.setenv("APP_PASSWORD", "correct horse")
    monkeypatch.setattr(api, "ocr_model", lambda: None)
    with TestClient(api.app) as client:
        with db.connect() as conn:
            conn.execute("TRUNCATE invoices RESTART IDENTITY CASCADE")
        assert client.post("/api/login", json={"password": "correct horse"}).status_code == 204
        yield client


@pytest.fixture
def send(client, lines, monkeypatch):
    def send(name, qr=None):
        monkeypatch.setattr(api, "find_qr", lambda page: qr)
        monkeypatch.setattr(api, "read", lambda ocr, source: (Image.new("RGB", (9, 9)), lines(name)))
        png = BytesIO()
        Image.new("RGB", (9, 9)).save(png, "PNG")
        response = client.post("/api/invoices", files={"file": (f"{name}.png", png.getvalue())})
        assert response.status_code == 201, response.text
        return response.json()
    return send


def test_good_approved_duplicate_held(client, send):
    first, second = send("1_clean"), send("4_duplicate")
    assert client.get("/api/invoices").json()[1]["untouched"] is True
    assert first["status"] == "approved" and len(first["invoice"]["items"]) == 3
    assert second["status"] == "needs_review"
    assert client.get("/api/invoices").json()[0]["problems"] == ["Same vendor and invoice number as invoice 1"]
    assert [i["id"] for i in client.get("/api/invoices?status=approved").json()] == [1]
    assert client.get("/api/invoices/1/page").content.startswith(b"\xff\xd8")


def test_correct_then_approve(client, send):
    send("3_bad_photo")
    fixed = client.patch("/api/invoices/1", json={"buyer_gstin": "27aaaaa0000a1z2"}).json()
    assert all(c["passed"] for c in fixed["checks"]) and fixed["status"] == "needs_review"
    done = client.post("/api/invoices/1/decision", json={"status": "approved"}).json()
    assert done["status"] == "approved"
    assert [(e["actor"], e["action"], e["old_value"], e["new_value"]) for e in done["history"]] == [
        ("system", "needs_review", None, None),
        ("person", "corrected", "27AAAAA0000A122", "27AAAAA0000A1Z2"),
        ("person", "approved", None, None),
    ]
    assert client.patch("/api/invoices/1", json={"total": "1"}).status_code == 409
    assert client.get("/api/invoices").json()[0]["untouched"] is False
    assert client.post("/api/invoices/1/decision", json={"status": "rejected"}).status_code == 409


def test_bad_correction_changes_nothing(client, send):
    before = send("3_bad_photo")
    for changes in ({"total": "abc"}, {"status": "approved"}, {"items.9.rate": "1"}, {"vendor": "X", "invoice_date": "soon"}):
        assert client.patch("/api/invoices/1", json=changes).status_code == 422
    assert client.get("/api/invoices/1").json() == before


def test_remove_item(client, send):
    before = send("2_wrong_total")
    after = client.patch("/api/invoices/1", json={f"items.0.{f}": None for f in ("name", "quantity", "rate", "amount")}).json()
    assert [i["name"] for i in after["invoice"]["items"]] == ["Desk lamp"]
    assert after["sources"]["items.0.rate"] == before["sources"]["items.1.rate"] and "items.1.rate" not in after["sources"]


def test_rejected_invoice_can_be_sent_again(client, send):
    send("3_bad_photo")
    client.post("/api/invoices/1/decision", json={"status": "rejected"})
    again = send("3_bad_photo")
    assert next(c for c in again["checks"] if c["name"] == "Not a duplicate")["passed"]


def test_two_copies_at_once(client, send, lines):
    send("5_wrong_tax_type")  # sets up the fake OCR
    from fields import extract
    invoice, sources = extract(lines("1_clean"))

    def add(_):
        with db.connect() as conn:
            return db.load(conn, db.create(conn, "x", b"x", b"x", invoice, sources))["status"]

    with ThreadPoolExecutor(4) as pool:
        assert sorted(pool.map(add, range(4))) == ["approved"] + ["needs_review"] * 3


def test_bad_uploads(client):
    assert client.post("/api/invoices", files={"file": ("a.png", b"not a picture")}).status_code == 422
    assert client.post("/api/invoices", files={"file": ("a.png", b"x" * (api.MAX_BYTES + 1))}).status_code == 413
    assert client.post("/api/invoices", files={"file": ("a.pdf", b"%PDF-1.4 rubbish")}).status_code == 422
    two_pages, page = BytesIO(), Image.new("RGB", (9, 9))
    page.save(two_pages, "PDF", save_all=True, append_images=[page])
    assert "one-page" in client.post("/api/invoices", files={"file": ("a.pdf", two_pages.getvalue())}).json()["detail"]
    assert client.get("/api/invoices/99").status_code == 404


def test_ai_helper_only_for_unknown_layouts(client, send, monkeypatch):
    calls = []

    def busy(*args):
        calls.append(args)
        raise api.llm.Unavailable("the free AI limit is used up or the model is busy")

    monkeypatch.setattr(api.llm, "find_fields", busy)
    assert send("1_clean")["status"] == "approved" and not calls
    held = send("6_new_layout")
    assert held["status"] == "needs_review" and len(calls) == 1
    assert "limit is used up" in held["note"]


def test_worse_ai_answer_is_ignored(client, send, monkeypatch):
    from fields import Invoice
    monkeypatch.setattr(api.llm, "find_fields", lambda *args: (Invoice(), {}))
    held = send("6_new_layout")
    assert held["invoice"]["vendor"] == "Konkan Hardware Stores" and "did no better" in held["note"]


def test_ai_helped_invoice_still_needs_a_person(client, send, lines, monkeypatch):
    from fields import extract
    good = extract(lines("1_clean"))
    monkeypatch.setattr(api.llm, "find_fields", lambda *args: good)
    held = send("6_new_layout")
    assert held["status"] == "needs_review" and [c["name"] for c in held["checks"] if not c["passed"]] == ["Layout is familiar"]
    assert not client.patch("/api/invoices/1", json={"vendor": "Sharma"}).json()["checks"][-1]["passed"]

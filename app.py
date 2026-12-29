"""The invoice API. Start with: python dev.py"""
import tempfile
from contextlib import asynccontextmanager
from functools import cache
from io import BytesIO
from threading import Lock
from typing import Literal

import numpy as np
import pypdfium2
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Response, UploadFile
from PIL import Image, ImageOps
from pydantic import BaseModel, ValidationError

import auth
import db
import llm
from checks import all_read, check
from fields import Invoice, Item, extract
from ocr import load_ocr, read
from qr import find_qr

MAX_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 40_000_000
Status = Literal["needs_review", "approved", "rejected"]


ocr_lock = Lock()  # one model, one page at a time
ocr_model = cache(load_ocr)  # loaded for the first upload, so the other pages open quickly


@asynccontextmanager
async def lifespan(app):
    auth.password()  # refuse to start unprotected
    db.start()
    yield
    db.pool.close()


app = FastAPI(title="Invoice System", lifespan=lifespan)
invoices = APIRouter(dependencies=[Depends(auth.require_login)])


def read_upload(data):
    """OCR an uploaded PDF or photo. Raises ValueError with a message for the person who uploaded it."""
    if data.startswith(b"%PDF"):
        try:
            with pypdfium2.PdfDocument(data) as pdf:
                pages = len(pdf)
        except pypdfium2.PdfiumError as error:
            raise ValueError("This PDF could not be opened.") from error
        if pages != 1:
            raise ValueError("Only one-page invoices are supported for now.")
        with tempfile.NamedTemporaryFile(suffix=".pdf") as file, ocr_lock:
            file.write(data)
            file.flush()
            return read(ocr_model(), file.name)
    try:
        photo = Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP"))
        if photo.width * photo.height > MAX_PIXELS:
            raise ValueError("This picture is too large. Use one under 40 megapixels.")
        photo = ImageOps.exif_transpose(photo).convert("RGB")  # phones store rotation separately
    except (OSError, SyntaxError, Image.DecompressionBombError) as error:
        raise ValueError("Upload a PDF, JPEG, PNG or WebP file.") from error
    with ocr_lock:
        return read(ocr_model(), np.array(photo)[:, :, ::-1])


def failures(invoice, sources):
    return sum(not c.passed for c in check(invoice, sources))


def understand(lines):
    """Find the fields with our own rules, and ask the LLM only if they leave gaps."""
    invoice, sources = extract(lines)
    if all_read(invoice).passed:
        return invoice, sources, None
    try:
        ai_invoice, ai_sources = llm.find_fields(lines, invoice.supply_state)
    except llm.Unavailable as error:
        return invoice, sources, f"Some fields were not found, and the AI helper could not be used: {error}"
    if failures(ai_invoice, ai_sources) >= failures(invoice, sources):
        return invoice, sources, "Some fields were not found, and the AI helper did no better"
    # Always reviewed: sums prove amounts, but nothing proves the AI chose the right date or number.
    return ai_invoice, ai_sources, "AI helped find these fields. Compare them with the page"


def found(record):
    if record is None:
        raise HTTPException(404, "Invoice not found.")
    return record


@invoices.post("/invoices", status_code=201)
def upload(file: UploadFile):
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "The file is over 10 MB.")
    try:
        page, lines = read_upload(data)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    jpeg = BytesIO()
    page.save(jpeg, "JPEG", quality=85)
    invoice, sources, note = understand(lines)
    with db.connect() as conn:
        return db.load(conn, db.create(conn, file.filename or "invoice", data, jpeg.getvalue(), invoice, sources, note, find_qr(page)))


@invoices.get("/invoices")
def list_invoices(status: Status | None = None):
    with db.connect() as conn:
        return db.recent(conn, status)


@invoices.get("/invoices/{invoice_id}")
def get_invoice(invoice_id: int):
    with db.connect() as conn:
        return found(db.load(conn, invoice_id))


@invoices.get("/invoices/{invoice_id}/page")
def get_page(invoice_id: int):
    with db.connect() as conn:
        row = found(conn.execute("SELECT page FROM invoices WHERE id = %s", (invoice_id,)).fetchone())
    return Response(row["page"], media_type="image/jpeg")


def set_field(values, field, value):
    """Set 'total' or 'items.0.rate'. An item number one past the end adds a row."""
    match field.split("."):
        case [name] if name in db.FIELDS:
            old, values[name] = values[name], value
            return old
        case ["items", index, name] if index.isdecimal() and int(index) <= len(values["items"]) and name in ("name", "quantity", "rate", "amount"):
            if int(index) == len(values["items"]):
                values["items"].append({})
            item = values["items"][int(index)]
            old, item[name] = item.get(name), value
            return old
    raise HTTPException(422, f"Unknown field: {field}")


def drop_empty_items(invoice, sources):
    """Clearing every value in a row removes it. Later rows move up, along with where they were read from."""
    kept = [i for i, item in enumerate(invoice.items) if any(value is not None for _, value in item)]
    moved = {f: s for f, s in sources.items() if not f.startswith("items.")}
    for new, old in enumerate(kept):
        moved |= {f"items.{new}.{f}": sources[f"items.{old}.{f}"] for f in Item.model_fields if f"items.{old}.{f}" in sources}
    return invoice.model_copy(update={"items": [invoice.items[i] for i in kept]}), moved


@invoices.patch("/invoices/{invoice_id}")
def correct(invoice_id: int, changes: dict[str, str | None]):
    """A person's corrections. Checks run again, but approving stays a separate step."""
    with db.connect() as conn:
        db.one_writer(conn)
        record = found(db.load(conn, invoice_id))
        if record["status"] != "needs_review":
            raise HTTPException(409, "Reopen this invoice before changing it.")
        values = record["invoice"].model_dump()
        for field, value in changes.items():
            value = (value or "").strip() or None
            if value and field.endswith("gstin"):
                value = value.upper()
            old = set_field(values, field, value)
            db.add_event(conn, invoice_id, "person", "corrected", field, None if old is None else str(old), value)
        try:
            invoice = Invoice.model_validate(values)
        except ValidationError as error:
            wrong = ", ".join(".".join(map(str, e["loc"])) for e in error.errors())
            raise HTTPException(422, f"Not a valid value for: {wrong}") from error
        invoice, sources = drop_empty_items(invoice, record["sources"])
        db.save(conn, invoice_id, invoice, sources)
        return db.load(conn, invoice_id)


class Decision(BaseModel):
    status: Status
    vendor_confirmed: bool = False  # the person called the vendor about an alarm


@invoices.post("/invoices/{invoice_id}/decision")
def decide(invoice_id: int, decision: Decision):
    """Approve, reject or reopen. A person may approve despite a failed check; the history records it."""
    with db.connect() as conn:
        db.one_writer(conn)
        record = found(db.load(conn, invoice_id))
        if (record["status"] == "needs_review") == (decision.status == "needs_review"):
            raise HTTPException(409, f"This invoice is already {record['status'].replace('_', ' ')}.")
        alarm = decision.status == "approved" and any(c.level == "alarm" and not c.passed for c in record["checks"])
        if alarm and not decision.vendor_confirmed:
            raise HTTPException(409, "Confirm this with the vendor before approving.")
        db.set_status(conn, invoice_id, decision.status, "person", "Confirmed with the vendor" if alarm else None)
        db.recheck_waiting(conn, record["invoice"])
        return db.load(conn, invoice_id)


app.include_router(auth.router, prefix="/api")
app.include_router(invoices, prefix="/api")

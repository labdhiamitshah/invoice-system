"""Everything that touches Postgres."""
import os

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from checks import Check, check
from fields import Invoice, Source
from qr import SignedQR

SCHEMA = """
CREATE TABLE IF NOT EXISTS invoices (
    id            BIGSERIAL PRIMARY KEY,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    status        TEXT NOT NULL CHECK (status IN ('needs_review', 'approved', 'rejected')),
    filename      TEXT NOT NULL,
    original      BYTEA NOT NULL,  -- shortcut: files live in Postgres, move to file storage when the database gets large
    page          BYTEA NOT NULL,  -- the upright JPEG that OCR read, so boxes line up
    sources       JSONB NOT NULL DEFAULT '{}',
    checks        JSONB NOT NULL DEFAULT '[]',
    note          TEXT,  -- set when the AI helper was needed
    vendor        TEXT,
    vendor_gstin  TEXT,
    number        TEXT,
    invoice_date  DATE,
    buyer         TEXT,
    buyer_gstin   TEXT,
    supply_state  TEXT,
    taxable       NUMERIC,
    cgst          NUMERIC,
    sgst          NUMERIC,
    igst          NUMERIC,
    total         NUMERIC
);
-- Added later, so databases made before them catch up
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS bank_account TEXT;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS ifsc TEXT;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS qr JSONB;
CREATE INDEX IF NOT EXISTS invoices_duplicate ON invoices (vendor_gstin, number);
CREATE TABLE IF NOT EXISTS items (
    invoice_id BIGINT NOT NULL REFERENCES invoices ON DELETE CASCADE,
    position   INT NOT NULL,
    name       TEXT,
    quantity   NUMERIC,
    rate       NUMERIC,
    amount     NUMERIC,
    PRIMARY KEY (invoice_id, position)
);
CREATE TABLE IF NOT EXISTS events (
    id         BIGSERIAL PRIMARY KEY,
    invoice_id BIGINT NOT NULL REFERENCES invoices ON DELETE CASCADE,
    at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor      TEXT NOT NULL,  -- 'system' or 'person'
    action     TEXT NOT NULL,  -- 'corrected', 'approved', 'rejected' or 'needs_review'
    field      TEXT,
    old_value  TEXT,
    new_value  TEXT
);
-- Supabase can serve public tables to anyone holding its public key. With no policies, this blocks that; our own login still works.
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE items ENABLE ROW LEVEL SECURITY;
ALTER TABLE events ENABLE ROW LEVEL SECURITY;
"""
FIELDS = [f for f in Invoice.model_fields if f != "items"]


pool = None


def start():
    """Open a few connections to reuse, because a new one to a hosted database takes over a second."""
    global pool
    pool = ConnectionPool(
        os.environ["DATABASE_URL"], min_size=1, max_size=5, kwargs={"row_factory": dict_row}, check=ConnectionPool.check_connection, open=True
    )
    with connect() as conn:
        conn.execute(SCHEMA)


def connect():
    """One transaction: commits when the `with` block ends, rolls back on an error."""
    return pool.connection()


def one_writer(conn):
    # shortcut: one change at a time, so two uploads can't miss each other. Lock per vendor if this ever gets busy.
    conn.execute("SELECT pg_advisory_xact_lock(1)")


def add_event(conn, invoice_id, actor, action, field=None, old=None, new=None):
    conn.execute(
        "INSERT INTO events (invoice_id, actor, action, field, old_value, new_value) VALUES (%s, %s, %s, %s, %s, %s)",
        (invoice_id, actor, action, field, old, new),
    )


def save(conn, invoice_id, invoice, sources):
    """Store the invoice's fields and rerun its checks. Returns the checks."""
    duplicate_of = None
    if invoice.vendor_gstin and invoice.number:
        earlier = conn.execute(
            """SELECT id FROM invoices WHERE vendor_gstin = %s AND upper(number) = upper(%s) AND id <> %s
               AND (status = 'approved' OR (status = 'needs_review' AND id < %s)) ORDER BY id LIMIT 1""",
            (invoice.vendor_gstin, invoice.number, invoice_id, invoice_id),
        ).fetchone()
        duplicate_of = earlier and earlier["id"]
    trusted = conn.execute(
        """SELECT bank_account AS account, ifsc, count(*) AS invoices FROM invoices
           WHERE vendor_gstin = %s AND status = 'approved' AND bank_account IS NOT NULL AND id <> %s
           GROUP BY bank_account, ifsc ORDER BY max(id) DESC""",
        (invoice.vendor_gstin, invoice_id),
    ).fetchall()
    confirmed = {e["field"] for e in conn.execute("SELECT field FROM events WHERE invoice_id = %s AND action = 'corrected'", (invoice_id,))}
    row = conn.execute("SELECT note, qr FROM invoices WHERE id = %s", (invoice_id,)).fetchone()
    checks = check(invoice, sources, duplicate_of, confirmed, row["note"], trusted, row["qr"] and SignedQR(**row["qr"]))
    conn.execute(
        f"UPDATE invoices SET checks = %s, sources = %s, {', '.join(f'{f} = %s' for f in FIELDS)} WHERE id = %s",
        (Jsonb([c.model_dump() for c in checks]), Jsonb({f: s.model_dump() for f, s in sources.items()}), *(getattr(invoice, f) for f in FIELDS), invoice_id),
    )
    conn.execute("DELETE FROM items WHERE invoice_id = %s", (invoice_id,))
    for i, item in enumerate(invoice.items):
        conn.execute("INSERT INTO items VALUES (%s, %s, %s, %s, %s, %s)", (invoice_id, i, item.name, item.quantity, item.rate, item.amount))
    return checks


def create(conn, filename, original, page, invoice, sources, note=None, qr=None):
    one_writer(conn)
    row = conn.execute(
        "INSERT INTO invoices (status, filename, original, page, note, qr) VALUES ('needs_review', %s, %s, %s, %s, %s) RETURNING id",
        (filename, original, page, note, qr and Jsonb(qr.model_dump(mode="json"))),
    ).fetchone()
    checks = save(conn, row["id"], invoice, sources)
    set_status(conn, row["id"], "approved" if all(c.passed for c in checks) else "needs_review", "system")
    return row["id"]


def set_status(conn, invoice_id, status, actor, detail=None):
    conn.execute("UPDATE invoices SET status = %s WHERE id = %s", (status, invoice_id))
    add_event(conn, invoice_id, actor, status, new=detail)


def recheck_waiting(conn, invoice):
    """After a decision, this vendor's waiting invoices may have a different trusted account or duplicate."""
    waiting = conn.execute("SELECT id FROM invoices WHERE vendor_gstin = %s AND status = 'needs_review'", (invoice.vendor_gstin,)).fetchall()
    for row in waiting:
        record = load(conn, row["id"])
        save(conn, row["id"], record["invoice"], record["sources"])


def load(conn, invoice_id):
    """One invoice with its items, checks and history, or None."""
    row = conn.execute(
        f"SELECT id, created_at, status, filename, note, sources, checks, {', '.join(FIELDS)} FROM invoices WHERE id = %s",
        (invoice_id,),
    ).fetchone()
    if row is None:
        return None
    items = conn.execute("SELECT name, quantity, rate, amount FROM items WHERE invoice_id = %s ORDER BY position", (invoice_id,)).fetchall()
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "status": row["status"],
        "filename": row["filename"],
        "note": row["note"],
        "invoice": Invoice(**{f: row[f] for f in FIELDS}, items=items),
        "sources": {f: Source(**s) for f, s in row["sources"].items()},
        "checks": [Check(**c) for c in row["checks"]],
        "history": conn.execute(
            "SELECT at, actor, action, field, old_value, new_value FROM events WHERE invoice_id = %s ORDER BY id", (invoice_id,)
        ).fetchall(),
    }


def recent(conn, status=None):
    # shortcut: newest 200 only, add paging when a company has more to look through
    return conn.execute(
        """SELECT id, created_at, status, vendor, number, invoice_date, total,
                  (SELECT coalesce(json_agg(c ->> 'problem'), '[]') FROM jsonb_array_elements(checks) c WHERE NOT (c ->> 'passed')::bool) AS problems,
                  NOT EXISTS (SELECT FROM events WHERE invoice_id = invoices.id AND actor = 'person') AS untouched
           FROM invoices WHERE %(status)s::text IS NULL OR status = %(status)s ORDER BY id DESC LIMIT 200""",
        {"status": status},
    ).fetchall()

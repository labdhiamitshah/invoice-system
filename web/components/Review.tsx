"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { StatusChip } from "./StatusChip";
import { correctInvoice, decideInvoice } from "@/lib/api";
import { FIELD_LABEL, fieldLabel, STATUS_LABEL } from "@/lib/format";
import type { InvoiceField, InvoiceRecord, ItemField, Status } from "@/lib/types";

const FIELDS: InvoiceField[] = [
  "vendor", "vendor_gstin", "number", "invoice_date", "buyer", "buyer_gstin", "supply_state", "taxable", "cgst", "sgst", "igst", "total",
];
const ITEM_FIELDS: ItemField[] = ["name", "quantity", "rate", "amount"];

/** The value the server has for "total" or "items.0.rate". */
function saved(record: InvoiceRecord, path: string) {
  const [first, index, field] = path.split(".");
  return (first === "items" ? record.invoice.items[Number(index)]?.[field as ItemField] : record.invoice[first as InvoiceField]) ?? "";
}

export function Review({ initial }: { initial: InvoiceRecord }) {
  const router = useRouter();
  const [record, setRecord] = useState(initial);
  const [draft, setDraft] = useState<Record<string, string>>({}); // edits not saved yet
  const [focused, setFocused] = useState<string | null>(null);
  const [page, setPage] = useState<{ width: number; height: number } | null>(null);
  const [extraRow, setExtraRow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const open = record.status === "needs_review";
  const edits = Object.fromEntries(Object.entries(draft).filter(([path, value]) => value.trim() !== saved(record, path)));
  const dirty = Object.keys(edits).length > 0;
  const failed = record.checks.filter((c) => !c.passed);
  // "Layout is familiar" only asks a person to look, so it doesn't make approving an override.
  const override = failed.some((c) => c.name !== "Layout is familiar");
  const box = focused ? record.sources[focused]?.box : undefined;
  const itemCount = record.invoice.items.length + (extraRow ? 1 : 0);

  async function run(action: () => Promise<InvoiceRecord>, done?: () => void) {
    setBusy(true);
    setError(null);
    try {
      setRecord(await action());
      done?.();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const save = (changes: Record<string, string | null>) =>
    run(() => correctInvoice(record.id, changes), () => {
      setDraft({});
      setExtraRow(false);
    });

  const decide = (status: Status) =>
    run(() => decideInvoice(record.id, status), () => {
      if (status !== "needs_review") router.push("/");
    });

  const input = (path: string, label?: string) => (
    <input
      id={path}
      aria-label={label}
      type={path === "invoice_date" ? "date" : "text"}
      inputMode={/taxable|gst$|total|quantity|rate|amount/.test(path) ? "decimal" : undefined}
      value={draft[path] ?? saved(record, path)}
      disabled={!open || busy}
      onChange={(e) => setDraft({ ...draft, [path]: e.target.value })}
      onFocus={() => setFocused(path)}
      onBlur={() => setFocused(null)}
    />
  );

  return (
    <main className="wide">
      <Link href="/" className="back">← All invoices</Link>
      <div className="title">
        <h1>{record.invoice.vendor ?? "Vendor not found"}</h1>
        <StatusChip status={record.status} />
      </div>
      <div className="review">
        <section className="paper" aria-label="Invoice picture">
          <div>
            {/* eslint-disable-next-line @next/next/no-img-element -- private, one-off picture from the API */}
            <img
              src={`/api/invoices/${record.id}/page`}
              alt={`Uploaded invoice ${record.filename}`}
              ref={(img) => {
                if (img?.complete && img.naturalWidth && !page) setPage({ width: img.naturalWidth, height: img.naturalHeight });
              }}
              onLoad={(e) => setPage({ width: e.currentTarget.naturalWidth, height: e.currentTarget.naturalHeight })}
            />
            {box && page && (
              <span
                className="mark"
                style={{
                  left: `${(box[0] / page.width) * 100}%`,
                  top: `${(box[1] / page.height) * 100}%`,
                  width: `${((box[2] - box[0]) / page.width) * 100}%`,
                  height: `${((box[3] - box[1]) / page.height) * 100}%`,
                }}
              />
            )}
          </div>
        </section>

        <div className="details">
          <section aria-labelledby="checks">
            <h2 id="checks">Checks</h2>
            <ul className="checks">
              {record.checks.map((c) => (
                <li key={c.name} className={c.passed ? undefined : "failed"}>
                  <div><span>{c.name}</span><strong>{c.passed ? "Passed" : "Check this"}</strong></div>
                  {c.problem && <p>{c.problem}</p>}
                  {open && Object.entries(c.suggestions).map(([path, value]) => (
                    <button key={path} className="button outline" disabled={busy} onClick={() => save({ ...edits, [path]: value })}>
                      Change {fieldLabel(path).replace(/^Item/, "item").replace(/^(Vendor|Buyer|Taxable|Total)/, (w) => w.toLowerCase())} to {value}
                    </button>
                  ))}
                </li>
              ))}
            </ul>
          </section>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (dirty) save(edits);
            }}
          >
            <h2>Invoice details</h2>
            {open && <p>Select a field to see where it was read. Fix anything that doesn’t match the picture.</p>}
            <div className="fields">
              {FIELDS.map((f) => (
                <div key={f}><label htmlFor={f}>{FIELD_LABEL[f]}</label>{input(f)}</div>
              ))}
            </div>
            <div className="scroll">
              <table className="items">
                <thead>
                  <tr>
                    {ITEM_FIELDS.map((f) => <th key={f} scope="col">{FIELD_LABEL[f]}</th>)}
                    {open && <th scope="col">Remove</th>}
                  </tr>
                </thead>
                <tbody>
                  {Array.from({ length: itemCount }, (_, i) => (
                    <tr key={i}>
                      {ITEM_FIELDS.map((f) => <td key={f}>{input(`items.${i}.${f}`, fieldLabel(`items.${i}.${f}`))}</td>)}
                      {open && (
                        <td>
                          <button
                            type="button"
                            className="button plain"
                            aria-label={`Remove item ${i + 1}`}
                            disabled={busy || dirty}
                            onClick={() =>
                              i < record.invoice.items.length
                                ? save(Object.fromEntries(ITEM_FIELDS.map((f) => [`items.${i}.${f}`, null])))
                                : setExtraRow(false)
                            }
                          >
                            Remove
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {open && (
              <div className="actions">
                <button type="submit" className="button" disabled={!dirty || busy}>Save and check again</button>
                {dirty && <button type="button" className="button plain" disabled={busy} onClick={() => { setDraft({}); setExtraRow(false); }}>Undo changes</button>}
                {!extraRow && <button type="button" className="button plain" disabled={busy} onClick={() => setExtraRow(true)}>Add an item</button>}
              </div>
            )}
          </form>

          {error && <p role="alert" className="error">{error}</p>}

          <section aria-labelledby="decision">
            <h2 id="decision">Decision</h2>
            {open ? (
              <>
                {dirty && <p>Save or undo your changes before deciding.</p>}
                <div className="actions">
                  <button className={override ? "button outline" : "button"} disabled={busy || dirty} onClick={() => decide("approved")}>
                    {override ? "Approve anyway" : "Approve"}
                  </button>
                  <button className="button danger" disabled={busy || dirty} onClick={() => decide("rejected")}>Reject</button>
                </div>
              </>
            ) : (
              <button className="button outline" disabled={busy} onClick={() => decide("needs_review")}>Reopen for review</button>
            )}
          </section>

          <section aria-labelledby="history">
            <h2 id="history">History</h2>
            <ul className="history">
              {record.history.map((e, i) => (
                <li key={i}>
                  <time dateTime={e.at} suppressHydrationWarning>
                    {new Date(e.at).toLocaleString("en-GB", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" })}
                  </time>{" "}
                  {e.action === "corrected"
                    ? `${fieldLabel(e.field!)} changed from ${e.old_value ?? "empty"} to ${e.new_value ?? "empty"}`
                    : `${e.action === "needs_review" ? (e.actor === "system" ? "Sent to review" : "Reopened") : STATUS_LABEL[e.action]} ${e.actor === "system" ? "automatically" : "by a person"}`}
                </li>
              ))}
            </ul>
          </section>
        </div>
      </div>
    </main>
  );
}

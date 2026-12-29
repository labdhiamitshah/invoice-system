"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Icon } from "./Icon";
import { StatusChip } from "./StatusChip";
import { Viewer } from "./Viewer";
import { correctInvoice, decideInvoice } from "@/lib/api";
import { FIELD_LABEL, fieldLabel, STATUS_LABEL } from "@/lib/format";
import type { InvoiceField, InvoiceRecord, ItemField, Status } from "@/lib/types";

const GROUPS: [string, InvoiceField[]][] = [
  ["Invoice", ["vendor", "vendor_gstin", "number", "invoice_date"]],
  ["Billed to", ["buyer", "buyer_gstin", "supply_state"]],
  ["Amounts", ["taxable", "cgst", "sgst", "igst", "total"]],
  ["Pay to", ["bank_account", "ifsc"]],
];
const ITEM_FIELDS: ItemField[] = ["name", "quantity", "rate", "amount"];
const LOW_CONFIDENCE = 0.95; // same as checks.py

/** The value the server has for "total" or "items.0.rate". */
function saved(record: InvoiceRecord, path: string) {
  const [first, index, field] = path.split(".");
  return (first === "items" ? record.invoice.items[Number(index)]?.[field as ItemField] : record.invoice[first as InvoiceField]) ?? "";
}

export function Review({ initial, queue }: { initial: InvoiceRecord; queue: number[] }) {
  const router = useRouter();
  const [record, setRecord] = useState(initial);
  const [draft, setDraft] = useState<Record<string, string>>({}); // edits not saved yet
  const [active, setActive] = useState<string | null>(null);
  const [extraRow, setExtraRow] = useState(false);
  const [vendorConfirmed, setVendorConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const open = record.status === "needs_review";
  const edits = Object.fromEntries(Object.entries(draft).filter(([path, value]) => value.trim() !== saved(record, path)));
  const dirty = Object.keys(edits).length > 0;
  const failed = record.checks.filter((c) => !c.passed);
  const passed = record.checks.filter((c) => c.passed);
  const override = failed.some((c) => c.level !== "ask");
  const alarming = failed.filter((c) => c.level === "alarm");
  const alarmed = alarming.flatMap((c) => c.fields);
  const flagged = failed.flatMap((c) => [...Object.keys(c.suggestions), ...c.fields]);
  const corrected = new Set(record.history.filter((e) => e.field).map((e) => e.field));
  const unsure = Object.keys(record.sources).filter((f) => record.sources[f].confidence < LOW_CONFIDENCE && !corrected.has(f));
  const itemCount = record.invoice.items.length + (extraRow ? 1 : 0);
  const others = queue.filter((id) => id !== record.id);
  const next = others.find((id) => id > record.id) ?? others[0];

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

  const clear = () => {
    setDraft({});
    setExtraRow(false);
    setVendorConfirmed(false); // a correction can change what there is to confirm
  };
  const save = (changes: Record<string, string | null>) => run(() => correctInvoice(record.id, changes), clear);
  const decide = (status: Status) =>
    run(() => decideInvoice(record.id, status, vendorConfirmed), () => {
      if (status !== "needs_review") router.push(next ? `/invoices/${next}` : "/");
    });

  const input = (path: string, label?: string) => (
    <input
      id={path}
      aria-label={label}
      className={alarmed.includes(path) ? "alarmed" : flagged.includes(path) ? "doubtful" : undefined}
      type={path === "invoice_date" ? "date" : "text"}
      inputMode={/taxable|[csi]gst$|total|quantity|rate|amount/.test(path) ? "decimal" : undefined}
      value={draft[path] ?? saved(record, path)}
      readOnly={!open || busy}
      onChange={(e) => setDraft({ ...draft, [path]: e.target.value })}
      onFocus={() => setActive(path)}
    />
  );

  return (
    <main className="workspace">
      <div className="reviewbar">
        <Link href="/" className="iconbutton" aria-label="All invoices"><Icon name="left" /></Link>
        <div className="who">
          <h1>{record.invoice.vendor ?? "Vendor not found"}</h1>
          <small>{record.invoice.number ?? "Number not found"}</small>
        </div>
        <StatusChip status={record.status} />
        {next !== undefined && <Link href={`/invoices/${next}`} className="button plain">Next to review ({others.length})<Icon name="right" /></Link>}
      </div>

      <Viewer record={record} active={active} doubtful={new Set([...flagged, ...unsure])} alarmed={new Set(alarmed)} onPick={(field) => document.getElementById(field)?.focus()} />

      <div className="panel">
        <div className="details">
          <section className={`verdict ${alarming.length ? "alarm" : failed.length ? "review" : "clear"}`} aria-label="Checks">
            <h2>
              <Icon name={failed.length ? "alert" : "check"} />
              {alarming.length ? "Don’t pay this yet" : failed.length ? `${failed.length} ${failed.length === 1 ? "thing" : "things"} to check` : "All checks passed"}
            </h2>
            {failed.map((c) => (
              <div key={c.name} className="problem">
                <p>{c.problem}</p>
                {open && Object.entries(c.suggestions).map(([path, value]) => (
                  <button key={path} className="fix" disabled={busy} onClick={() => save({ ...edits, [path]: value })}>
                    <span>{fieldLabel(path)}</span><s>{saved(record, path)}</s><Icon name="right" size={16} /><b>{value}</b><em>Use this</em>
                  </button>
                ))}
              </div>
            ))}
            {passed.length > 0 && (
              <details>
                <summary>{failed.length ? `${passed.length} ${passed.length === 1 ? "check" : "checks"} passed` : "See what was checked"}</summary>
                <ul>{passed.map((c) => <li key={c.name}><Icon name="check" size={16} /><span>{c.name}{c.note && <small>{c.note}</small>}</span></li>)}</ul>
              </details>
            )}
          </section>

          <form
            id="details"
            onSubmit={(e) => {
              e.preventDefault();
              if (dirty) save(edits);
            }}
          >
            {GROUPS.map(([title, fields]) => (
              <fieldset key={title}>
                <legend>{title}</legend>
                <div className="fields">
                  {fields.map((f) => (
                    <div key={f}>
                      <div className="label">
                        <label htmlFor={f}>{FIELD_LABEL[f]}</label>
                        {unsure.includes(f) && <small>{Math.round(record.sources[f].confidence * 100)}% sure</small>}
                      </div>
                      {input(f)}
                    </div>
                  ))}
                </div>
              </fieldset>
            ))}
            <fieldset>
              <legend>Items</legend>
              <div className="scroll">
                <table className="items">
                  <thead>
                    <tr>
                      {ITEM_FIELDS.map((f) => <th key={f} scope="col">{FIELD_LABEL[f]}</th>)}
                      {open && <th scope="col"><span className="hidden">Remove</span></th>}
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
                              className="iconbutton"
                              aria-label={`Remove item ${i + 1}`}
                              title={dirty ? "Save or undo your changes first" : "Remove item"}
                              disabled={busy || dirty}
                              onClick={() =>
                                i < record.invoice.items.length
                                  ? save(Object.fromEntries(ITEM_FIELDS.map((f) => [`items.${i}.${f}`, null])))
                                  : setExtraRow(false)
                              }
                            >
                              <Icon name="cross" size={16} />
                            </button>
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {open && !extraRow && <button type="button" className="button plain" disabled={busy} onClick={() => setExtraRow(true)}><Icon name="plus" size={16} />Add an item</button>}
            </fieldset>
          </form>

          <details className="history">
            <summary>History ({record.history.length})</summary>
            <ol>
              {record.history.map((e, i) => (
                <li key={i}>
                  {e.action === "corrected"
                    ? `${fieldLabel(e.field!)} changed from ${e.old_value ?? "empty"} to ${e.new_value ?? "empty"}`
                    : `${e.action === "needs_review" ? (e.actor === "system" ? "Sent to review" : "Reopened") : STATUS_LABEL[e.action]} ${e.actor === "system" ? "automatically" : "by a person"}${e.new_value ? `. ${e.new_value}` : ""}`}
                  <time dateTime={e.at}>
                    {new Date(e.at).toLocaleString("en-GB", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" })}
                  </time>
                </li>
              ))}
            </ol>
          </details>
        </div>

        <div className="decision">
          {error && <p role="alert" className="error">{error}</p>}
          {!open ? (
            <button className="button outline" disabled={busy} onClick={() => decide("needs_review")}>Reopen for review</button>
          ) : dirty ? (
            <>
              <button type="submit" form="details" className="button" disabled={busy}>Save and check again</button>
              <button className="button plain" disabled={busy} onClick={clear}>Undo changes</button>
            </>
          ) : (
            <>
              {alarming.length > 0 && (
                <label className="confirm">
                  <input type="checkbox" checked={vendorConfirmed} onChange={(e) => setVendorConfirmed(e.target.checked)} />
                  I called the vendor on a number we already had, and this is correct
                </label>
              )}
              <button className={override ? "button outline" : "button approve"} disabled={busy || (alarming.length > 0 && !vendorConfirmed)} onClick={() => decide("approved")}>
                <Icon name="check" />{override ? "Approve anyway" : "Approve"}
              </button>
              <button className="button danger" disabled={busy} onClick={() => decide("rejected")}><Icon name="cross" />Reject</button>
            </>
          )}
        </div>
      </div>
    </main>
  );
}

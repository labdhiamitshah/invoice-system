"use client";

import Link from "next/link";
import { useState } from "react";
import { Icon } from "./Icon";
import { StatusChip } from "./StatusChip";
import { day, money, STATUS_LABEL } from "@/lib/format";
import type { InvoiceRow, Status } from "@/lib/types";

const TABS: (Status | "all")[] = ["needs_review", "approved", "rejected", "all"];

function why({ status, problems, untouched }: InvoiceRow) {
  if (status === "rejected") return "Rejected by a person";
  if (status === "approved") return untouched ? "All checks passed" : `Approved by a person${problems.length ? " despite a failed check" : ""}`;
  if (!problems.length) return "Ready to approve";
  return problems.length === 1 ? problems[0] : `${problems[0]} (and ${problems.length - 1} more)`;
}

export function InvoiceList({ invoices }: { invoices: InvoiceRow[] }) {
  const [tab, setTab] = useState<Status | "all">("all");
  const [query, setQuery] = useState("");

  const inTab = (t: Status | "all") => invoices.filter((i) => t === "all" || i.status === t);
  const value = (rows: InvoiceRow[]) => money(rows.reduce((sum, i) => sum + Number(i.total ?? 0), 0));
  const search = query.trim().toLowerCase();
  const shown = inTab(tab).filter((i) => `${i.vendor ?? ""} ${i.number ?? ""}`.toLowerCase().includes(search));
  const waiting = inTab("needs_review");
  const automatic = inTab("approved").filter((i) => i.untouched).length;

  if (!invoices.length) {
    return (
      <main className="page">
        <div className="empty">
          <Icon name="inbox" size={40} />
          <h1>No invoices yet</h1>
          <p>Upload a PDF or photo. It will be read and checked, then approved or added to your review list.</p>
          <Link href="/upload" className="button"><Icon name="upload" />Upload invoices</Link>
        </div>
      </main>
    );
  }
  return (
    <main className="page">
      <div className="top">
        <div>
          <h1>{waiting.length ? `${waiting.length} ${waiting.length === 1 ? "invoice needs" : "invoices need"} your review` : "Nothing left to review"}</h1>
          <p>{automatic} of {invoices.length} approved automatically</p>
        </div>
        <div className="actions">
          {waiting.length > 0 && <Link href={`/invoices/${waiting.at(-1)!.id}`} className="button">Start reviewing<Icon name="right" /></Link>}
          <Link href="/upload" className="button outline"><Icon name="upload" />Upload</Link>
        </div>
      </div>

      <div className="tiles" role="group" aria-label="Filter by status">
        {TABS.map((t) => (
          <button key={t} className={t} aria-pressed={t === tab} onClick={() => setTab(t)}>
            <span>{t === "all" ? "All invoices" : STATUS_LABEL[t]}</span>
            <strong>{inTab(t).length}</strong>
            <span>{value(inTab(t))}</span>
          </button>
        ))}
      </div>

      <section className="card">
        <div className="cardhead">
          <h2>{tab === "all" ? "All invoices" : STATUS_LABEL[tab]}</h2>
          <input type="search" aria-label="Search by vendor or invoice number" placeholder="Search vendor or number" value={query} onChange={(e) => setQuery(e.target.value)} />
        </div>
        {shown.length ? (
          <table className="list">
            <thead>
              <tr>
                <th scope="col">Vendor</th>
                <th scope="col">Date</th>
                <th scope="col" className="number">Total</th>
                <th scope="col">Status</th>
                <th scope="col">Why</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((i) => (
                <tr key={i.id}>
                  <th scope="row">
                    <div className="vendor">
                      <span className="avatar" aria-hidden="true">{(i.vendor ?? "?")[0].toUpperCase()}</span>
                      <div>
                        <Link href={`/invoices/${i.id}`}>{i.vendor ?? "Vendor not found"}</Link>
                        <small>{i.number ?? "Number not found"}</small>
                      </div>
                    </div>
                  </th>
                  <td>{day(i.invoice_date)}</td>
                  <td className="number">{money(i.total)}</td>
                  <td><StatusChip status={i.status} /></td>
                  <td>{why(i)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="none">{query ? "No invoices match your search." : "Nothing here."}</p>
        )}
      </section>
    </main>
  );
}

"use client";

import Link from "next/link";
import { useState } from "react";
import { StatusChip } from "./StatusChip";
import { day, money, STATUS_LABEL } from "@/lib/format";
import type { InvoiceRow, Status } from "@/lib/types";

const TABS: (Status | "all")[] = ["all", "needs_review", "approved", "rejected"];

function why({ status, problems }: InvoiceRow) {
  if (status === "rejected") return "Rejected by a person";
  if (status === "approved") return problems.length ? "Approved by a person despite a failed check" : "All checks passed";
  if (!problems.length) return "All checks pass now. Ready to approve.";
  return problems.length === 1 ? problems[0] : `${problems[0]} (and ${problems.length - 1} more)`;
}

export function InvoiceList({ invoices }: { invoices: InvoiceRow[] }) {
  const [tab, setTab] = useState<Status | "all">("all");
  const [query, setQuery] = useState("");

  const inTab = (t: Status | "all") => invoices.filter((i) => t === "all" || i.status === t);
  const search = query.trim().toLowerCase();
  const shown = inTab(tab).filter((i) => `${i.vendor ?? ""} ${i.number ?? ""}`.toLowerCase().includes(search));
  const waiting = inTab("needs_review").length;

  if (!invoices.length) {
    return (
      <main>
        <h1>No invoices yet</h1>
        <p>Upload a PDF or photo. It will be read, checked, then approved or added to your review list.</p>
        <div><Link href="/upload" className="button">Upload invoice</Link></div>
      </main>
    );
  }
  return (
    <main>
      <h1>{waiting ? `${waiting} ${waiting === 1 ? "invoice needs" : "invoices need"} your review` : "Nothing left to review"}</h1>
      <div className="tools">
        {TABS.map((t) => (
          <button key={t} className="tab" aria-pressed={t === tab} onClick={() => setTab(t)}>
            {t === "all" ? "All" : STATUS_LABEL[t]} ({inTab(t).length})
          </button>
        ))}
        <label className="search">
          Search
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Vendor or invoice number" />
        </label>
      </div>
      {shown.length ? (
        <div className="scroll">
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
                    <Link href={`/invoices/${i.id}`}>{i.vendor ?? "Vendor not found"}</Link>
                    <div>{i.number ?? "Number not found"}</div>
                  </th>
                  <td>{day(i.invoice_date)}</td>
                  <td className="number">{money(i.total)}</td>
                  <td><StatusChip status={i.status} /></td>
                  <td>{why(i)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p>No invoices match. Try another filter or search.</p>
      )}
    </main>
  );
}

"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { Icon } from "@/components/Icon";
import { StatusChip } from "@/components/StatusChip";
import { uploadInvoice } from "@/lib/api";
import type { InvoiceRecord } from "@/lib/types";

const MAX_BYTES = 10 * 1024 * 1024; // same limit as app.py

type Job = { name: string; state: "waiting" | "reading" | "done" | "failed"; record?: InvoiceRecord; error?: string };

export default function Upload() {
  const router = useRouter();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [over, setOver] = useState(false);
  const running = useRef(false);
  const busy = jobs.some((j) => j.state === "waiting" || j.state === "reading");

  async function upload(files: File[]) {
    if (!files.length || running.current) return;
    running.current = true;
    setJobs(files.map((f) => ({ name: f.name, state: "waiting" })));
    const update = (index: number, change: Partial<Job>) => setJobs((all) => all.map((j, i) => (i === index ? { ...j, ...change } : j)));
    for (const [i, file] of files.entries()) { // one at a time, as the server reads one page at a time
      update(i, { state: "reading" });
      try {
        if (file.size > MAX_BYTES) throw new Error("The file is over 10 MB.");
        const record = await uploadInvoice(file);
        if (files.length === 1) return router.push(`/invoices/${record.id}`);
        update(i, { state: "done", record });
      } catch (e) {
        update(i, { state: "failed", error: (e as Error).message });
      }
    }
    running.current = false;
  }

  return (
    <main className="page narrow">
      <h1>Upload invoices</h1>
      <div
        className={over ? "drop over" : "drop"}
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setOver(false);
          upload([...e.dataTransfer.files]);
        }}
      >
        <Icon name="upload" size={36} />
        <strong>Drop invoices here</strong>
        <p>PDF, JPEG, PNG or WebP. One page each, up to 10 MB.</p>
        <input
          id="file"
          type="file"
          multiple
          disabled={busy}
          accept=".pdf,image/jpeg,image/png,image/webp"
          onChange={(e) => {
            upload([...(e.target.files ?? [])]);
            e.target.value = ""; // so the same file can be chosen again after an error
          }}
        />
        <label htmlFor="file" className="button">Choose files</label>
      </div>
      {jobs.length > 0 && (
        <section className="card" aria-live="polite">
          <ul className="jobs">
            {jobs.map((j, i) => (
              <li key={i}>
                <Icon name="file" />
                <div>
                  <b>{j.record?.invoice.vendor ?? j.name}</b>
                  <small className={j.error ? "bad" : undefined}>
                    {j.error ?? { waiting: "Waiting", reading: "Reading and checking. New layouts take longer.", done: j.name, failed: "" }[j.state]}
                  </small>
                </div>
                {j.state === "reading" && <span className="spinner" />}
                {j.record && <><StatusChip status={j.record.status} /><Link href={`/invoices/${j.record.id}`}>Open</Link></>}
              </li>
            ))}
          </ul>
        </section>
      )}
      {!busy && jobs.some((j) => j.record) && <div><Link href="/" className="button">See all invoices<Icon name="right" /></Link></div>}
    </main>
  );
}

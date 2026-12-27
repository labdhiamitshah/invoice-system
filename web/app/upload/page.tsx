"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { uploadInvoice } from "@/lib/api";

const MAX_BYTES = 10 * 1024 * 1024; // same limit as app.py

export default function Upload() {
  const router = useRouter();
  const [reading, setReading] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function upload(file: File | undefined) {
    if (!file || reading) return;
    if (file.size > MAX_BYTES) return setError("The file is over 10 MB.");
    setError(null);
    setReading(file.name);
    try {
      const record = await uploadInvoice(file);
      router.push(`/invoices/${record.id}`);
    } catch (e) {
      setError((e as Error).message);
      setReading(null);
    }
  }

  return (
    <main className="narrow">
      <Link href="/" className="back">← All invoices</Link>
      <h1>Upload an invoice</h1>
      <div
        className="drop"
        aria-busy={reading !== null}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          upload(e.dataTransfer.files[0]);
        }}
      >
        {reading ? (
          <p role="status"><strong>Reading {reading}…</strong><br />This usually takes a few seconds, or longer for a layout it hasn’t seen.</p>
        ) : (
          <>
            <label htmlFor="file"><strong>Choose a PDF or photo, or drop it here</strong></label>
            <input
              id="file"
              type="file"
              accept=".pdf,image/jpeg,image/png,image/webp"
              onChange={(e) => {
                upload(e.target.files?.[0]);
                e.target.value = ""; // so the same file can be chosen again after an error
              }}
            />
            <p>One page, up to 10 MB. Make sure the whole invoice is visible.</p>
          </>
        )}
      </div>
      {error && <p role="alert" className="error">{error}</p>}
    </main>
  );
}

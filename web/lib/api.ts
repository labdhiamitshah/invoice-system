import type { InvoiceRecord, Status } from "./types";

async function send(path: string, init: RequestInit): Promise<InvoiceRecord> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, init);
  } catch {
    throw new Error("Could not connect. Check your connection and try again.");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(typeof body?.detail === "string" ? body.detail : "The invoice service did not answer. Try again in a moment.");
  }
  return body;
}

const json = (method: string, body: unknown) => ({
  method,
  headers: { "content-type": "application/json" },
  body: JSON.stringify(body),
});

export function uploadInvoice(file: File) {
  const body = new FormData();
  body.append("file", file);
  return send("/invoices", { method: "POST", body });
}

export const correctInvoice = (id: number, changes: Record<string, string | null>) => send(`/invoices/${id}`, json("PATCH", changes));

export const decideInvoice = (id: number, status: Status) => send(`/invoices/${id}/decision`, json("POST", { status }));

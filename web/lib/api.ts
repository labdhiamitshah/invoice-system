import type { InvoiceRecord, Status } from "./types";

/** Reload fully when logging in or out, so no page from the other state stays in memory. */
export function restart(path: "/" | "/login") {
  location.assign(path);
}

async function send<T = InvoiceRecord>(path: string, init: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, init);
  } catch {
    throw new Error("Could not connect. Check your connection and try again.");
  }
  const body = await response.json().catch(() => null);
  if (response.status === 401 && path !== "/login") restart("/login"); // the session ran out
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

export const login = (password: string) => send<null>("/login", json("POST", { password }));

export const logout = () => send<null>("/logout", { method: "POST" });

export function uploadInvoice(file: File) {
  const body = new FormData();
  body.append("file", file);
  return send("/invoices", { method: "POST", body });
}

export const correctInvoice = (id: number, changes: Record<string, string | null>) => send(`/invoices/${id}`, json("PATCH", changes));

export const decideInvoice = (id: number, status: Status, vendorConfirmed: boolean) =>
  send(`/invoices/${id}/decision`, json("POST", { status, vendor_confirmed: vendorConfirmed }));

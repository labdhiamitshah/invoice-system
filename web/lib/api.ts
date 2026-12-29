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

const MAX_BYTES = 4 * 1024 * 1024; // Vercel refuses requests over 4.5 MB

/** Phone photos are often too big to send, so make them smaller. Text stays readable at this size. */
async function shrink(file: File): Promise<Blob> {
  if (file.size <= MAX_BYTES) return file;
  if (!file.type.startsWith("image/")) throw new Error("This PDF is over 4 MB. Try a photo or a smaller PDF.");
  const picture = await createImageBitmap(file).catch(() => {
    throw new Error("Upload a PDF, JPEG, PNG or WebP file.");
  });
  for (const longest of [3500, 2500]) {
    const scale = Math.min(1, longest / Math.max(picture.width, picture.height));
    const canvas = document.createElement("canvas");
    canvas.width = picture.width * scale;
    canvas.height = picture.height * scale;
    canvas.getContext("2d")!.drawImage(picture, 0, 0, canvas.width, canvas.height);
    const smaller = await new Promise<Blob | null>((done) => canvas.toBlob(done, "image/jpeg", 0.85));
    if (smaller && smaller.size <= MAX_BYTES) return smaller;
  }
  throw new Error("This picture is too large. Try a smaller one.");
}

export async function uploadInvoice(file: File) {
  const body = new FormData();
  body.append("file", await shrink(file), file.name);
  return send("/invoices", { method: "POST", body });
}

export const correctInvoice = (id: number, changes: Record<string, string | null>) => send(`/invoices/${id}`, json("PATCH", changes));

export const decideInvoice = (id: number, status: Status, vendorConfirmed: boolean) =>
  send(`/invoices/${id}/decision`, json("POST", { status, vendor_confirmed: vendorConfirmed }));

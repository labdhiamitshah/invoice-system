import { connection } from "next/server";
import { InvoiceList } from "@/components/InvoiceList";
import { BACKEND_URL } from "@/lib/backend";
import type { InvoiceRow } from "@/lib/types";

export default async function Home() {
  await connection(); // always show the latest invoices, never a page saved at build time
  const response = await fetch(`${BACKEND_URL}/invoices`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Invoice service returned ${response.status}`);
  const invoices: InvoiceRow[] = await response.json();
  return <InvoiceList invoices={invoices} />;
}

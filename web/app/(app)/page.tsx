import { InvoiceList } from "@/components/InvoiceList";
import { load } from "@/lib/server";
import type { InvoiceRow } from "@/lib/types";

export default async function Home() {
  return <InvoiceList invoices={await load<InvoiceRow[]>("/invoices")} />;
}

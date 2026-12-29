import { notFound } from "next/navigation";
import { Review } from "@/components/Review";
import { load } from "@/lib/server";
import type { InvoiceRecord, InvoiceRow } from "@/lib/types";

export default async function InvoicePage({ params }: PageProps<"/invoices/[id]">) {
  const { id } = await params;
  if (!/^\d{1,15}$/.test(id)) notFound();
  const [record, waiting] = await Promise.all([
    load<InvoiceRecord>(`/invoices/${id}`),
    load<InvoiceRow[]>("/invoices?status=needs_review"),
  ]);
  const queue = waiting.map((i) => i.id).reverse(); // oldest first
  return <Review key={id} initial={record} queue={queue} />;
}

import { notFound } from "next/navigation";
import { Review } from "@/components/Review";
import { BACKEND_URL } from "@/lib/backend";

export default async function InvoicePage({ params }: PageProps<"/invoices/[id]">) {
  const { id } = await params;
  if (!/^\d{1,15}$/.test(id)) notFound();
  const response = await fetch(`${BACKEND_URL}/invoices/${id}`, { cache: "no-store" });
  if (response.status === 404) notFound();
  if (!response.ok) throw new Error(`Invoice service returned ${response.status}`);
  return <Review initial={await response.json()} />;
}

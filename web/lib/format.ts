import type { Status } from "./types";

export const STATUS_LABEL: Record<Status, string> = { needs_review: "Needs review", approved: "Approved", rejected: "Rejected" };

export const FIELD_LABEL: Record<string, string> = {
  vendor: "Vendor",
  vendor_gstin: "Vendor GSTIN",
  number: "Invoice number",
  invoice_date: "Invoice date",
  buyer: "Buyer",
  buyer_gstin: "Buyer GSTIN",
  supply_state: "Place of supply (state code)",
  taxable: "Taxable amount (₹)",
  cgst: "CGST (₹)",
  sgst: "SGST (₹)",
  igst: "IGST (₹)",
  total: "Total (₹)",
  bank_account: "Bank account",
  ifsc: "IFSC",
  name: "Item",
  quantity: "Qty",
  rate: "Rate (₹)",
  amount: "Amount (₹)",
};

/** "items.1.rate" -> "Item 2 rate" */
export function fieldLabel(path: string) {
  const [first, index, field] = path.split(".");
  if (first === "items") return `Item ${Number(index) + 1} ${field === "name" ? "name" : FIELD_LABEL[field].replace(" (₹)", "").toLowerCase()}`;
  return FIELD_LABEL[path].replace(/ \(.*\)/, "");
}

export function money(value: string | number | null) {
  if (value === null) return "Not found";
  return Number(value).toLocaleString("en-IN", { style: "currency", currency: "INR" });
}

export function day(value: string | null) {
  if (!value) return "Not found";
  return new Date(`${value}T00:00:00Z`).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" });
}

// Shapes returned by app.py. Amounts are strings so no paise are lost.
export type Status = "needs_review" | "approved" | "rejected";

export type InvoiceRow = {
  id: number;
  status: Status;
  vendor: string | null;
  number: string | null;
  invoice_date: string | null;
  total: string | number | null;
  problems: string[];
  untouched: boolean; // no person has changed or decided it
};

export type ItemField = "name" | "quantity" | "rate" | "amount";
export type Item = Record<ItemField, string | null>;

export type InvoiceField =
  | "vendor" | "vendor_gstin" | "number" | "invoice_date" | "buyer" | "buyer_gstin" | "supply_state"
  | "taxable" | "cgst" | "sgst" | "igst" | "total" | "bank_account" | "ifsc";

export type Check = {
  name: string;
  passed: boolean;
  problem: string | null;
  suggestions: Record<string, string>;
  level: "ask" | "problem" | "alarm"; // ask: just needs a look. alarm: may be fraud
  fields: string[];
  note: string | null;
};

export type InvoiceRecord = {
  id: number;
  status: Status;
  filename: string;
  invoice: Record<InvoiceField, string | null> & { items: Item[] };
  sources: Record<string, { text: string; confidence: number; box: [number, number, number, number] }>;
  checks: Check[];
  history: {
    at: string;
    actor: "system" | "person";
    action: "corrected" | Status;
    field: string | null;
    old_value: string | null;
    new_value: string | null;
  }[];
};

import { STATUS_LABEL } from "@/lib/format";
import type { Status } from "@/lib/types";

export function StatusChip({ status }: { status: Status }) {
  return <span className={`chip ${status}`}>{STATUS_LABEL[status]}</span>;
}

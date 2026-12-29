import { Icon } from "./Icon";
import { STATUS_LABEL } from "@/lib/format";
import type { Status } from "@/lib/types";

const ICON = { needs_review: "alert", approved: "check", rejected: "cross" } as const;

export function StatusChip({ status }: { status: Status }) {
  return <span className={`chip ${status}`}><Icon name={ICON[status]} size={14} />{STATUS_LABEL[status]}</span>;
}

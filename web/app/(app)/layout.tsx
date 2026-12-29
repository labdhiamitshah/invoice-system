import { Sidebar } from "@/components/Sidebar";

export default function AppLayout({ children }: LayoutProps<"/">) {
  return <div className="shell"><Sidebar />{children}</div>;
}

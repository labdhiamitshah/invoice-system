"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Icon } from "./Icon";
import { logout, restart } from "@/lib/api";

export function Sidebar() {
  const path = usePathname();
  const [failed, setFailed] = useState(false);
  return (
    <aside className="sidebar">
      <Link href="/" className="brand"><span><Icon name="file" size={18} /></span>Invoice review</Link>
      <nav aria-label="Main">
        <Link href="/" aria-current={path === "/" || path.startsWith("/invoices") ? "page" : undefined}><Icon name="inbox" />Invoices</Link>
        <Link href="/upload" aria-current={path === "/upload" ? "page" : undefined}><Icon name="upload" />Upload</Link>
      </nav>
      <button onClick={() => logout().then(() => restart("/login"), () => setFailed(true))}>
        <Icon name="logout" />{failed ? "Try logging out again" : "Log out"}
      </button>
    </aside>
  );
}

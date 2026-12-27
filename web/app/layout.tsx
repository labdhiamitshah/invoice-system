import type { Metadata } from "next";
import { Hanken_Grotesk } from "next/font/google";
import Link from "next/link";
import "./globals.css";

const font = Hanken_Grotesk({ subsets: ["latin", "latin-ext"] });

export const metadata: Metadata = {
  title: "Invoice review",
  description: "Read GST invoices, check them, and review the doubtful ones.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={font.className}>
      <body>
        <header className="bar">
          <Link href="/" className="brand">Invoice review</Link>
          <Link href="/upload" className="button light">Upload invoice</Link>
        </header>
        {children}
      </body>
    </html>
  );
}

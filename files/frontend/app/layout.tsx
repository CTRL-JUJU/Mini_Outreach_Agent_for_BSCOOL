import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Outreach Review",
  description: "Human-in-the-loop outreach drafts. Draft mode only, never sends email.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="bg-zinc-50 antialiased">{children}</body>
    </html>
  );
}

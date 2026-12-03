import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "IPL 2027 Auction War-Room Analytics Engine",
  description: "Real-time franchise squad optimizer, live scarcity inflation radar, and hybrid feed console for IPL 2027 Mini-Auction.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="bg-slate-950 text-slate-100 antialiased selection:bg-emerald-500/30">
        {children}
      </body>
    </html>
  );
}

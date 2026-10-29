import type { Metadata } from "next";
import { Roboto } from "next/font/google";
import "./globals.css";
import "./stitch.css";

const roboto = Roboto({
  variable: "--font-roboto",
  subsets: ["latin"],
  weight: ["400", "500", "700"],
});

export const metadata: Metadata = {
  title: "Alder Legal · Legal Operations Workspace",
  description:
    "The Alder Legal operations workspace for commercial enquiries, verified documents and accountable next actions.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html
      lang="en"
      className={`${roboto.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col font-sans">{children}</body>
    </html>
  );
}

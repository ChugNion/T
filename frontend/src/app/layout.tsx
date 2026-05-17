import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Trend Hunter Agent",
  description: "Discover startup opportunities from online discussions",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}

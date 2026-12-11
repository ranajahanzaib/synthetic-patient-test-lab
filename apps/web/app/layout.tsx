import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = {
  title: "FHIR Workbench",
  description: "Synthetic patients. Real integration confidence.",
};
export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

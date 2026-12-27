import "./font.css";
import "./tokens.css";
import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Aftershock | Event recovery",
  description: "Compare repairs, approve schedule changes and check the public calendar.",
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

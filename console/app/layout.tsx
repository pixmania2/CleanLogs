import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Schibsted_Grotesk } from "next/font/google";

import "./globals.css";

const font = Schibsted_Grotesk({ subsets: ["latin"], variable: "--font" });

export const metadata: Metadata = {
  title: "CleanLogs",
  description:
    "We break a food delivery platform on purpose, then ask an AI what went wrong. Replay 12 recorded incidents and check its answers.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={font.variable}>
      <body>{children}</body>
    </html>
  );
}

import type { Metadata, Viewport } from "next";
import { JetBrains_Mono, Schibsted_Grotesk } from "next/font/google";
import type { ReactNode } from "react";

import "./globals.css";

const font = Schibsted_Grotesk({ subsets: ["latin"], variable: "--font" });
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--mono" });

const title = "CleanLogs";
const description =
  "We break a food delivery platform on purpose, then ask an AI what went wrong. Replay 12 recorded incidents and check its answers.";

export const metadata: Metadata = {
  title,
  description,
  openGraph: { title, description, type: "website", siteName: title },
  twitter: { card: "summary_large_image" },
};

export const viewport: Viewport = { themeColor: "#07040f", colorScheme: "dark" };

// Decides before the first paint whether to play the intro: once a session, and never with reduced motion.
const INTRO = `try{if(!sessionStorage.getItem("cleanlogs-intro")&&!matchMedia("(prefers-reduced-motion:reduce)").matches)document.documentElement.setAttribute("data-intro","")}catch(e){}`;

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${font.variable} ${mono.variable}`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: INTRO }} />
      </head>
      {/* Browser extensions such as Grammarly add attributes to the body before React loads. */}
      <body suppressHydrationWarning>{children}</body>
    </html>
  );
}

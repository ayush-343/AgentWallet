import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import localFont from "next/font/local";
import Script from "next/script";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono",
  display: "swap",
});

// "block" hides icons until the font is ready. "swap" would flash their names as text.
const materialSymbols = localFont({
  src: "../node_modules/material-symbols/material-symbols-outlined.woff2",
  weight: "100 700",
  variable: "--font-icons",
  display: "block",
});

export const metadata: Metadata = {
  title: "AgentWallet — Autonomous AI Agent Financial Control Plane",
  description:
    "Deterministic policy engine, category envelopes, scoped agent keys, human approval gates, and live Razorpay Test Mode payments.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <head>
        <Script
          src="https://checkout.razorpay.com/v1/checkout.js"
          strategy="lazyOnload"
        />
      </head>
      <body
        suppressHydrationWarning
        className={`${inter.variable} ${jetbrainsMono.variable} ${materialSymbols.variable} font-sans min-h-screen bg-[#070B14] text-slate-100 antialiased selection:bg-cyan-500 selection:text-black`}
      >
        {children}
      </body>
    </html>
  );
}

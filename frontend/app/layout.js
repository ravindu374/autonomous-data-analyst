import { Archivo, Hanken_Grotesk, IBM_Plex_Mono } from "next/font/google";
import "./globals.css";

// Fonts and their roles are fixed in DESIGN.md. adjustFontFallback is off because
// next/font would otherwise generate an Arial-based fallback face.
const display = Archivo({
  subsets: ["latin"],
  axes: ["wdth"],
  variable: "--ff-display",
  adjustFontFallback: false,
});

const body = Hanken_Grotesk({
  subsets: ["latin"],
  variable: "--ff-body",
  adjustFontFallback: false,
});

const mono = IBM_Plex_Mono({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--ff-mono",
  adjustFontFallback: false,
});

export const metadata = {
  title: "DataMind — Autonomous SQL Analyst",
  description: "Ask your PostgreSQL database questions in plain English.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en" className={`${display.variable} ${body.variable} ${mono.variable}`}>
      <body>{children}</body>
    </html>
  );
}

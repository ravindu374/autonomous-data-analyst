import { Brygada_1918, Schibsted_Grotesk, Martian_Mono } from "next/font/google";
import "./globals.css";

// Display + reading serif: a revival of a 1918 Polish book face.
const display = Brygada_1918({
  subsets: ["latin"],
  style: ["normal", "italic"],
  variable: "--ff-display",
});

// Interface text: a newspaper-house grotesk.
const body = Schibsted_Grotesk({
  subsets: ["latin"],
  variable: "--ff-body",
});

// SQL, figures and labels; the width axis gives the condensed receipt look.
const mono = Martian_Mono({
  subsets: ["latin"],
  axes: ["wdth"],
  variable: "--ff-mono",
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

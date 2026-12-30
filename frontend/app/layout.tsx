import type { Metadata } from "next";
import { Fraunces, Inter } from "next/font/google";
import Disclaimer from "@/components/Disclaimer";
import Nav from "@/components/Nav";
import "./globals.css";

const inter = Inter({
  variable: "--font-inter",
  subsets: ["latin"],
});

const fraunces = Fraunces({
  variable: "--font-fraunces",
  subsets: ["latin"],
  axes: ["opsz", "SOFT"],
  style: ["normal", "italic"],
});

export const metadata: Metadata = {
  title: "Health Guideline Assistant",
  description:
    "Ask questions about the WHO guidelines for malaria, with cited sources. Demo project, not medical advice.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${inter.variable} ${fraunces.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col">
        <Nav />
        {children}
        <Disclaimer />
      </body>
    </html>
  );
}

import type { Metadata } from "next";
import { IBM_Plex_Sans_Arabic, Inter } from "next/font/google";
import { AppShell } from "@/components/app-shell";
import { Toaster } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });
const plexArabic = IBM_Plex_Sans_Arabic({
  subsets: ["arabic"], weight: ["400", "500", "600"], variable: "--font-plex-arabic", display: "swap",
});

export const metadata: Metadata = {
  title: "Chikaya — Traitement intelligent des réclamations",
  description: "Prototype de traitement multi-agents des réclamations citoyennes (démonstration, données fictives)",
  robots: { index: false, follow: false },
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="fr" className={`${inter.variable} ${plexArabic.variable}`}>
      <body className="min-h-screen antialiased">
        <TooltipProvider delayDuration={150}>
          <AppShell>{children}</AppShell>
          <Toaster position="top-right" richColors closeButton />
        </TooltipProvider>
      </body>
    </html>
  );
}

import type { Metadata } from "next";
import { Nav } from "@/components/nav";
import "./globals.css";

export const metadata: Metadata = {
  title: "Réclamations citoyennes",
  description: "Prototype de traitement multi-agents des réclamations (démonstration, données fictives)",
  robots: { index: false, follow: false },
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="fr">
      <body className="min-h-screen antialiased">
        <Nav />
        <main className="mx-auto max-w-7xl px-4 py-6">{children}</main>
        <footer className="mx-auto max-w-7xl px-4 pb-6 text-xs text-slate-500">
          Prototype pédagogique, ENSA Béni Mellal. Données entièrement fictives. Toute réponse
          est validée par un agent avant envoi.
        </footer>
      </body>
    </html>
  );
}

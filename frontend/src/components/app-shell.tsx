"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import {
  FilePlus2, Inbox, LayoutDashboard, LogOut, Map as MapIcon, Menu, MessageSquareText, ShieldCheck, X,
} from "lucide-react";
import { cn } from "@/lib/utils";

const LINKS = [
  { href: "/validation", label: "Validation", icon: Inbox, hint: "File des dossiers à valider" },
  { href: "/soumettre", label: "Soumettre", icon: FilePlus2, hint: "Déposer une réclamation" },
  { href: "/carte", label: "Carte", icon: MapIcon, hint: "Réclamations et signaux faibles" },
  { href: "/tableau-de-bord", label: "Tableau de bord", icon: LayoutDashboard, hint: "Indicateurs" },
  { href: "/audit", label: "Audit", icon: ShieldCheck, hint: "Journal des décisions" },
];

export function Logo({ className, inverted = false }: { className?: string; inverted?: boolean }) {
  return (
    <div className={cn("flex items-center gap-2.5", className)}>
      <span className={cn("flex size-9 shrink-0 items-center justify-center rounded-lg",
        inverted ? "bg-sidebar-primary text-sidebar-primary-foreground" : "bg-primary text-primary-foreground")}>
        <MessageSquareText className="size-5" aria-hidden />
      </span>
      <span className="leading-tight">
        <span className="block text-base font-semibold tracking-tight">Chikaya</span>
        <span className={cn("block text-[11px]", inverted ? "text-sidebar-muted" : "text-muted-foreground")}>
          Traitement intelligent des réclamations
        </span>
      </span>
    </div>
  );
}

function NavLinks({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  return (
    <ul className="space-y-1">
      {LINKS.map(({ href, label, icon: Icon, hint }) => {
        const active = pathname.startsWith(href);
        return (
          <li key={href}>
            <Link href={href} onClick={onNavigate} aria-current={active ? "page" : undefined} title={hint}
              className={cn(
                "flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm font-medium transition-colors",
                active
                  ? "bg-sidebar-primary text-sidebar-primary-foreground shadow-sm"
                  : "text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground")}>
              <Icon className="size-[18px] shrink-0" aria-hidden />
              {label}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

async function logout() {
  await fetch("/api/logout", { method: "POST" });
  // Rechargement complet voulu : efface tout état client après la déconnexion.
  // eslint-disable-next-line @next/next/no-location-assign-relative-destination
  window.location.href = "/login";
}

function SidebarFooter() {
  return (
    <div className="space-y-3 border-t border-sidebar-border pt-4">
      <p className="rounded-md bg-sidebar-accent px-3 py-2 text-xs text-sidebar-foreground">
        Démonstration : données fictives uniquement.
      </p>
      <button onClick={logout}
        className="flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-sm text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground">
        <LogOut className="size-[18px]" aria-hidden /> Se déconnecter
      </button>
    </div>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  useEffect(() => {
    document.body.style.overflow = open ? "hidden" : "";
  }, [open]);

  if (pathname === "/login") return <>{children}</>;

  return (
    <div className="min-h-screen lg:pl-64">
      {/* Barre latérale fixe (écran large) */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col bg-sidebar p-4 text-sidebar-foreground lg:flex"
        aria-label="Navigation principale">
        <Logo inverted className="mb-8 px-1 text-white" />
        <nav className="flex-1"><NavLinks /></nav>
        <SidebarFooter />
      </aside>

      {/* En-tête et tiroir (portable) */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b bg-sidebar px-4 py-2 text-white lg:hidden">
        <Logo inverted />
        <button onClick={() => setOpen(true)} aria-label="Ouvrir le menu" aria-expanded={open}
          className="flex size-11 items-center justify-center rounded-lg hover:bg-sidebar-accent">
          <Menu className="size-5" aria-hidden />
        </button>
      </header>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <button className="absolute inset-0 bg-black/40" aria-label="Fermer le menu" onClick={() => setOpen(false)} />
          <div className="absolute inset-y-0 left-0 flex w-72 flex-col bg-sidebar p-4 text-sidebar-foreground">
            <div className="mb-8 flex items-center justify-between">
              <Logo inverted className="text-white" />
              <button onClick={() => setOpen(false)} aria-label="Fermer le menu"
                className="flex size-11 items-center justify-center rounded-lg hover:bg-sidebar-accent">
                <X className="size-5" aria-hidden />
              </button>
            </div>
            <nav className="flex-1"><NavLinks onNavigate={() => setOpen(false)} /></nav>
            <SidebarFooter />
          </div>
        </div>
      )}

      <main className="mx-auto w-full max-w-[1600px] px-4 py-6 sm:px-6 lg:px-8">{children}</main>
      <footer className="mx-auto max-w-[1600px] px-4 pb-6 text-xs text-muted-foreground sm:px-6 lg:px-8">
        Prototype académique (ENSA Béni Mellal), sans lien avec le portail national chikaya.ma.
        Données entièrement fictives. Toute réponse est validée par un agent avant envoi.
      </footer>
    </div>
  );
}

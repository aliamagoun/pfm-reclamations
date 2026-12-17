"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/validation", label: "Validation" },
  { href: "/soumettre", label: "Soumettre" },
  { href: "/carte", label: "Carte" },
  { href: "/tableau-de-bord", label: "Tableau de bord" },
  { href: "/audit", label: "Audit" },
];

export function Nav() {
  const pathname = usePathname();
  if (pathname === "/login") return null;

  async function logout() {
    await fetch("/api/logout", { method: "POST" });
    // Rechargement complet voulu : efface tout état client après la déconnexion.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.href = "/login";
  }

  return (
    <header className="border-b border-slate-200 bg-white">
      <nav className="mx-auto flex max-w-7xl items-center gap-1 px-4 py-2" aria-label="Navigation principale">
        <span className="mr-4 font-semibold text-slate-800">Réclamations citoyennes</span>
        {LINKS.map((link) => {
          const active = pathname.startsWith(link.href);
          return (
            <Link key={link.href} href={link.href} aria-current={active ? "page" : undefined}
              className={`rounded-md px-3 py-1.5 text-sm ${active
                ? "bg-slate-800 text-white" : "text-slate-600 hover:bg-slate-100"}`}>
              {link.label}
            </Link>
          );
        })}
        <button onClick={logout} className="ml-auto text-sm text-slate-500 hover:text-slate-800">
          Se déconnecter
        </button>
      </nav>
    </header>
  );
}

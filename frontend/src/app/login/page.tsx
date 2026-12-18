"use client";

import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Bot, FlaskConical, Languages, Loader2, LockKeyhole, ShieldCheck, UserCheck } from "lucide-react";
import { Logo } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const POINTS = [
  { icon: Languages, title: "Français, arabe et darija", text: "Classement par thème, urgence, service et sentiment." },
  { icon: Bot, title: "Quatre agents coordonnés", text: "Trieur, Enquêteur, Rédacteur et Superviseur à règles explicites." },
  { icon: UserCheck, title: "Validation humaine obligatoire", text: "Aucune réponse n'est envoyée sans la décision d'un agent." },
  { icon: ShieldCheck, title: "Données protégées", text: "Masquage des données personnelles et journal d'audit chaîné." },
];

function LoginForm() {
  const params = useSearchParams();
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const response = await fetch("/api/login", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password }),
    });
    setBusy(false);
    if (response.ok) {
      const next = params.get("next");
      // Redirection interne uniquement (pas d'URL externe dans ?next=).
      window.location.href = next && next.startsWith("/") && !next.startsWith("//") ? next : "/validation";
    } else {
      setError((await response.json().catch(() => ({}))).detail ?? "Échec de la connexion");
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <section className="relative hidden overflow-hidden bg-sidebar p-10 text-sidebar-foreground lg:flex lg:flex-col">
        {/* Motif géométrique discret (losanges) */}
        <svg aria-hidden className="pointer-events-none absolute -right-24 -bottom-24 size-[28rem] text-sidebar-accent" viewBox="0 0 200 200">
          <defs>
            <pattern id="zellige" width="40" height="40" patternUnits="userSpaceOnUse">
              <path d="M20 0 L40 20 L20 40 L0 20 Z" fill="none" stroke="currentColor" strokeWidth="2" />
              <circle cx="20" cy="20" r="4" fill="currentColor" />
            </pattern>
          </defs>
          <rect width="200" height="200" fill="url(#zellige)" />
        </svg>
        <Logo inverted className="text-white" />
        <div className="relative mt-auto max-w-lg">
          <h1 className="text-3xl font-semibold leading-tight text-white">
            Des réclamations citoyennes traitées plus vite, toujours sous contrôle humain.
          </h1>
          <ul className="mt-8 space-y-5">
            {POINTS.map(({ icon: Icon, title, text }) => (
              <li key={title} className="flex gap-3">
                <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-sidebar-accent text-sidebar-primary">
                  <Icon className="size-[18px]" aria-hidden />
                </span>
                <span>
                  <span className="block font-medium text-white">{title}</span>
                  <span className="text-sm text-sidebar-muted">{text}</span>
                </span>
              </li>
            ))}
          </ul>
          <p className="mt-10 text-xs text-sidebar-muted">Projet de fin de module — ENSA Béni Mellal, IA générative et agentique.</p>
        </div>
      </section>

      <section className="flex flex-col items-center justify-center px-4 py-10">
        <div className="w-full max-w-sm">
          <Logo className="mb-8 lg:hidden" />
          <div className="mb-6 flex items-start gap-2 rounded-lg border border-accent-foreground/20 bg-accent px-3 py-2.5 text-sm text-accent-foreground">
            <FlaskConical className="mt-0.5 size-4 shrink-0" aria-hidden />
            <span><strong>Démonstration</strong> — données entièrement fictives. Ne saisissez aucune donnée réelle.</span>
          </div>
          <h2 className="text-xl font-semibold">Connexion</h2>
          <p className="mt-1 text-sm text-muted-foreground">Accès réservé : saisissez le mot de passe communiqué.</p>
          <form onSubmit={submit} className="mt-6 space-y-4">
            <div className="space-y-2">
              <Label htmlFor="password">Mot de passe</Label>
              <div className="relative">
                <LockKeyhole className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
                <Input id="password" type="password" autoComplete="current-password" value={password} required
                  aria-invalid={!!error} aria-describedby={error ? "login-error" : undefined}
                  onChange={(e) => setPassword(e.target.value)} className="h-11 bg-white pl-9" />
              </div>
              {error && <p id="login-error" role="alert" className="text-sm text-destructive">{error}</p>}
            </div>
            <Button type="submit" disabled={busy} className="h-11 w-full text-sm">
              {busy ? <><Loader2 className="animate-spin" aria-hidden /> Vérification…</> : "Entrer"}
            </Button>
          </form>
          <p className="mt-8 text-xs text-muted-foreground">
            Prototype académique (ENSA Béni Mellal), sans lien avec le portail national chikaya.ma.
          </p>
        </div>
      </section>
    </div>
  );
}

export default function LoginPage() {
  return <Suspense><LoginForm /></Suspense>;
}

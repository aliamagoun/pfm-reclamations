"use client";

import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";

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
    <form onSubmit={submit} className="mx-auto mt-20 max-w-sm rounded-lg border border-slate-200 bg-white p-6">
      <h1 className="text-xl font-semibold">Réclamations citoyennes</h1>
      <p className="mt-1 text-sm text-slate-600">Démonstration réservée : saisissez le mot de passe communiqué.</p>
      <label htmlFor="password" className="mt-5 block text-sm font-medium">Mot de passe</label>
      <input id="password" type="password" autoComplete="current-password" value={password} required
        onChange={(e) => setPassword(e.target.value)}
        className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2" />
      {error && <p role="alert" className="mt-2 text-sm text-red-700">{error}</p>}
      <button disabled={busy} className="mt-4 w-full rounded-md bg-slate-800 py-2 text-white disabled:opacity-50">
        {busy ? "Vérification…" : "Entrer"}
      </button>
    </form>
  );
}

export default function LoginPage() {
  return <Suspense><LoginForm /></Suspense>;
}

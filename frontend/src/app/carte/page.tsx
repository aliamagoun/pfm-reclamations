"use client";

import { useEffect, useMemo, useState } from "react";
import { ComplaintMap } from "@/components/complaint-map";
import { api } from "@/lib/api";
import { STATUS_NAMES, THEME_COLORS, date, label } from "@/lib/format";
import type { MapPoint, Signal, Taxonomy } from "@/lib/types";
import { Alert, Card, PageTitle } from "@/components/ui";

const COMMUNES = ["Béni Mellal", "Fquih Ben Salah", "Kasba Tadla", "Khouribga", "Oued Zem", "Azilal", "Khénifra", "Demnate"];

export default function MapPage() {
  const [taxonomy, setTaxonomy] = useState<Taxonomy | null>(null);
  const [points, setPoints] = useState<MapPoint[]>([]);
  const [signals, setSignals] = useState<Signal[]>([]);
  const [filters, setFilters] = useState({ theme: "", commune: "", status: "", since: "", until: "" });
  const [error, setError] = useState("");

  useEffect(() => {
    api<Taxonomy>("taxonomy").then(setTaxonomy).catch((e) => setError(e.message));
    api<Signal[]>("signals").then(setSignals).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    const query = new URLSearchParams(Object.entries(filters).filter(([, v]) => v));
    api<MapPoint[]>(`map?${query}`).then(setPoints).catch((e) => setError(e.message));
  }, [filters]);

  const shownSignals = useMemo(() => signals.filter((s) =>
    (!filters.theme || s.theme === filters.theme) && (!filters.commune || s.commune === filters.commune)), [signals, filters]);

  function set(key: keyof typeof filters, value: string) {
    setFilters({ ...filters, [key]: value });
  }

  const select = "mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5";
  return (
    <>
      <PageTitle subtitle="Réclamations géolocalisées (historique synthétique et nouveaux dossiers) et zones de signal faible.">
        Carte des réclamations
      </PageTitle>
      {error && <div className="mb-4"><Alert tone="error">{error}</Alert></div>}
      <div className="mb-4 grid gap-3 sm:grid-cols-5">
        <label className="text-sm">Thème
          <select className={select} value={filters.theme} onChange={(e) => set("theme", e.target.value)}>
            <option value="">Tous</option>
            {taxonomy?.labels.theme.map((t) => <option key={t} value={t}>{label(t)}</option>)}
          </select>
        </label>
        <label className="text-sm">Commune
          <select className={select} value={filters.commune} onChange={(e) => set("commune", e.target.value)}>
            <option value="">Toutes</option>
            {COMMUNES.map((c) => <option key={c}>{c}</option>)}
          </select>
        </label>
        <label className="text-sm">Statut
          <select className={select} value={filters.status} onChange={(e) => set("status", e.target.value)}>
            <option value="">Tous</option>
            {taxonomy?.statuses.map((s) => <option key={s} value={s}>{STATUS_NAMES[s] ?? s}</option>)}
          </select>
        </label>
        <label className="text-sm">Depuis
          <input type="date" className={select} value={filters.since} onChange={(e) => set("since", e.target.value)} />
        </label>
        <label className="text-sm">Jusqu&apos;au
          <input type="date" className={select} value={filters.until} onChange={(e) => set("until", e.target.value)} />
        </label>
      </div>
      <div className="grid gap-4 lg:grid-cols-[1fr_16rem]">
        <ComplaintMap points={points} signals={shownSignals} />
        <div className="space-y-4">
          <Card title={`Légende (${points.length} points)`}>
            <ul className="space-y-1 text-sm">
              {Object.entries(THEME_COLORS).map(([theme, color]) => (
                <li key={theme} className="flex items-center gap-2">
                  <span className="inline-block h-3 w-3 rounded-full" style={{ background: color }} aria-hidden />{label(theme)}
                </li>
              ))}
            </ul>
            <p className="mt-2 text-xs text-slate-500">
              Gros points : nouveaux dossiers. Contour noir : doublon probable. Cercle rouge pointillé : signal faible.
            </p>
          </Card>
          <Card title="Signaux faibles">
            {shownSignals.length ? (
              <ul className="space-y-2 text-sm">
                {shownSignals.map((s) => (
                  <li key={`${s.commune}-${s.theme}-${s.day}`}>
                    <strong>{label(s.theme)}</strong>, {s.commune}<br />
                    <span className="text-xs text-slate-600">{date(s.day, false)} : {s.count} en 2 jours (habituel {s.baseline.toFixed(1)})</span>
                  </li>
                ))}
              </ul>
            ) : <p className="text-sm text-slate-500">Aucun signal.</p>}
          </Card>
        </div>
      </div>
    </>
  );
}

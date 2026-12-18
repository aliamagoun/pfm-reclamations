"use client";

import { useEffect, useMemo, useState } from "react";
import { Crosshair, Filter, Map as MapIcon, Radar, RotateCcw } from "lucide-react";
import { ComplaintMap, type MapFocus } from "@/components/complaint-map";
import { api } from "@/lib/api";
import { STATUS_NAMES, THEME_COLORS, date, label } from "@/lib/format";
import type { MapPoint, Signal, Taxonomy } from "@/lib/types";
import { EmptyState, ErrorState, PageHeader, ThemeDot } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

const COMMUNES = ["Béni Mellal", "Fquih Ben Salah", "Kasba Tadla", "Khouribga", "Oued Zem", "Azilal", "Khénifra", "Demnate"];
const ALL = "__all__";
const EMPTY = { theme: "", commune: "", status: "", since: "", until: "" };

export default function MapPage() {
  const [taxonomy, setTaxonomy] = useState<Taxonomy | null>(null);
  const [points, setPoints] = useState<MapPoint[] | null>(null);
  const [signals, setSignals] = useState<Signal[]>([]);
  const [filters, setFilters] = useState(EMPTY);
  const [focus, setFocus] = useState<MapFocus>(null);
  const [selectedSignal, setSelectedSignal] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    api<Taxonomy>("taxonomy").then(setTaxonomy).catch((e) => setError(e.message));
    api<Signal[]>("signals").then(setSignals).catch((e) => setError(e.message));
  }, [attempt]);

  useEffect(() => {
    const query = new URLSearchParams(Object.entries(filters).filter(([, v]) => v));
    api<MapPoint[]>(`map?${query}`).then((p) => { setPoints(p); setError(""); }).catch((e) => setError(e.message));
  }, [filters, attempt]);

  const shownSignals = useMemo(() => signals.filter((s) =>
    (!filters.theme || s.theme === filters.theme) && (!filters.commune || s.commune === filters.commune)), [signals, filters]);

  function set(key: keyof typeof filters, value: string) {
    setFilters({ ...filters, [key]: value === ALL ? "" : value });
  }

  const active = Object.values(filters).some(Boolean);
  const selectBox = (key: "theme" | "commune" | "status", title: string, options: [string, React.ReactNode][]) => (
    <div className="space-y-1.5">
      <Label htmlFor={`f-${key}`}>{title}</Label>
      <Select value={filters[key] || ALL} onValueChange={(v) => set(key, v)}>
        <SelectTrigger id={`f-${key}`} className="h-10 w-full bg-white"><SelectValue /></SelectTrigger>
        <SelectContent>
          <SelectItem value={ALL}>Tous</SelectItem>
          {options.map(([value, text]) => <SelectItem key={value} value={value}>{text}</SelectItem>)}
        </SelectContent>
      </Select>
    </div>
  );

  return (
    <>
      <PageHeader icon={MapIcon} title="Carte des réclamations"
        description="Réclamations géolocalisées (historique synthétique et nouveaux dossiers) et zones de signal faible. Les points proches sont regroupés : zoomez ou cliquez sur un groupe." />
      {error && <div className="mb-4"><ErrorState message={error} onRetry={() => setAttempt((a) => a + 1)} /></div>}

      <Card className="mb-4">
        <CardContent>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[repeat(5,1fr)_auto] lg:items-end">
            {selectBox("theme", "Thème", (taxonomy?.labels.theme ?? []).map((t) => [t,
              <span key={t} className="inline-flex items-center gap-2"><ThemeDot theme={t} />{label(t)}</span>]))}
            {selectBox("commune", "Commune", COMMUNES.map((c) => [c, c]))}
            {selectBox("status", "Statut", (taxonomy?.statuses ?? []).map((s) => [s, STATUS_NAMES[s] ?? s]))}
            <div className="space-y-1.5">
              <Label htmlFor="f-since">Depuis</Label>
              <Input id="f-since" type="date" value={filters.since} onChange={(e) => set("since", e.target.value)} className="h-10 bg-white" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="f-until">Jusqu&apos;au</Label>
              <Input id="f-until" type="date" value={filters.until} onChange={(e) => set("until", e.target.value)} className="h-10 bg-white" />
            </div>
            <Button variant="ghost" disabled={!active} onClick={() => setFilters(EMPTY)} className="h-10">
              <RotateCcw aria-hidden /> Réinitialiser
            </Button>
          </div>
        </CardContent>
      </Card>

      <div className="grid items-start gap-4 xl:grid-cols-[1fr_20rem]">
        <div className="relative">
          {points === null && <Skeleton className="absolute inset-0 z-10 rounded-xl" />}
          <ComplaintMap points={points ?? []} signals={shownSignals} focus={focus} />
        </div>
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center justify-between">
                <span className="flex items-center gap-2"><Filter className="size-4 text-primary" aria-hidden />Légende</span>
                <Badge variant="secondary" className="tabular-nums">{points?.length ?? "…"} points</Badge>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <ul className="grid grid-cols-2 gap-x-3 gap-y-1.5">
                {Object.keys(THEME_COLORS).map((theme) => (
                  <li key={theme}>
                    <button onClick={() => set("theme", filters.theme === theme ? ALL : theme)}
                      aria-pressed={filters.theme === theme}
                      className={cn("flex w-full items-center gap-2 rounded-md px-1.5 py-1 text-left hover:bg-muted",
                        filters.theme === theme && "bg-secondary font-medium")}>
                      <ThemeDot theme={theme} className="size-3" />{label(theme)}
                    </button>
                  </li>
                ))}
              </ul>
              <ul className="space-y-1.5 border-t pt-3 text-xs text-muted-foreground">
                <li className="flex items-center gap-2"><span className="size-3.5 rounded-full border-2 border-white bg-slate-400 shadow" aria-hidden />Gros point : nouveau dossier</li>
                <li className="flex items-center gap-2"><span className="size-3.5 rounded-full border-[3px] border-foreground bg-slate-400" aria-hidden />Contour noir : doublon probable</li>
                <li className="flex items-center gap-2"><span className="cluster-badge size-5 border-2 text-[10px]" aria-hidden>9</span>Groupe de points proches</li>
                <li className="flex items-center gap-2"><span className="size-3.5 rounded-full border-2 border-dashed border-danger-ink bg-danger-soft" aria-hidden />Zone de signal faible</li>
              </ul>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2"><Radar className="size-4 text-destructive" aria-hidden />Signaux faibles</CardTitle>
            </CardHeader>
            <CardContent>
              {shownSignals.length ? (
                <ul className="space-y-2">
                  {shownSignals.map((s) => {
                    const key = `${s.commune}-${s.theme}-${s.day}`;
                    return (
                      <li key={key}>
                        <button disabled={s.lat == null}
                          onClick={() => { setSelectedSignal(key); setFocus({ lat: s.lat!, lon: s.lon!, zoom: 13, key: Date.now() }); }}
                          className={cn("w-full rounded-lg border p-3 text-left transition-all hover:border-destructive/40",
                            selectedSignal === key && "border-destructive ring-2 ring-destructive/15")}>
                          <span className="flex items-center justify-between gap-2">
                            <span className="flex items-center gap-2 font-medium"><ThemeDot theme={s.theme} />{label(s.theme)}</span>
                            <Crosshair className="size-4 text-muted-foreground" aria-hidden />
                          </span>
                          <span className="mt-0.5 block text-sm">{s.commune}</span>
                          <span className="mt-1 block text-xs text-muted-foreground">
                            {date(s.day, false)} · <strong className="text-danger-ink">{s.count}</strong> en 2 jours (habituel {s.baseline.toFixed(1)})
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              ) : <EmptyState icon={Radar} title="Aucun signal">Aucun pic détecté pour ces filtres.</EmptyState>}
            </CardContent>
          </Card>
        </div>
      </div>
    </>
  );
}

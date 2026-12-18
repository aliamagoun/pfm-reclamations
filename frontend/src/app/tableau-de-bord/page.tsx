"use client";

import { useEffect, useState } from "react";
import {
  BookOpenText, CheckCircle2, Clock, FlaskConical, Timer, Copy, FileStack, Hourglass, LayoutDashboard, PenLine, Target, TriangleAlert,
  type LucideIcon,
} from "lucide-react";
import { F1ByLanguage, HorizontalBars } from "@/components/charts";
import { ErrorState, PageHeader } from "@/components/common";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api } from "@/lib/api";
import { LANGUAGE_NAMES, STATUS_NAMES, THEME_COLORS, label } from "@/lib/format";
import { cn } from "@/lib/utils";

interface Kpi {
  by_status: Record<string, number>;
  by_language: Record<string, number>;
  by_theme: Record<string, number>;
  by_commune: Record<string, number>;
  reviews: {
    total: number; accepted: number; edited: number; rejected: number;
    mean_duration_s: number | null; median_duration_s: number | null;
  };
  time_saved?: {
    label: "estimation"; manual_s: number; manual_low_s: number; manual_high_s: number;
    manual_measured: boolean; manual_n: number; review_median_s: number;
    saved_s: number; saved_low_s: number; saved_high_s: number; saved_ratio: number;
  } | null;
  corrections_by_field: Record<string, number>;
  pending: number;
  draft_acceptance_rate?: number;
  classification_gold?: {
    n: number; f1: Record<string, Record<string, number>>;
    f1_by_language?: Record<string, Record<string, number>>;
  };
  investigation?: {
    rag_recall: Record<string, Record<string, number>>;
    duplicates: Record<string, { precision: number; recall: number; f1: number }>;
  };
}

const TARGET = 0.85;
const FIELD_NAMES: Record<string, string> = { theme: "Thème", urgency: "Urgence", service: "Service", sentiment: "Sentiment" };

function Stat({ icon: Icon, title, value, hint, tone = "neutral" }: {
  icon: LucideIcon; title: string; value: string; hint?: string; tone?: "neutral" | "ok" | "warn";
}) {
  return (
    <Card className="gap-0 py-4">
      <CardContent className="flex items-start gap-3">
        <span className={cn("flex size-10 shrink-0 items-center justify-center rounded-lg",
          tone === "ok" ? "bg-success-soft text-success-ink" : tone === "warn" ? "bg-warning-soft text-warning-ink" : "bg-secondary text-primary")}>
          <Icon className="size-5" aria-hidden />
        </span>
        <div className="min-w-0">
          <p className="text-xs font-medium text-muted-foreground">{title}</p>
          <p className="text-2xl font-semibold tabular-nums">{value}</p>
          {hint && <p className="mt-0.5 text-xs text-muted-foreground">{hint}</p>}
        </div>
      </CardContent>
    </Card>
  );
}

function TimeSavedCard({ estimate }: { estimate: NonNullable<Kpi["time_saved"]> }) {
  return (
    <Card className="gap-0 border-dashed py-4">
      <CardContent className="flex flex-wrap items-center gap-x-8 gap-y-3">
        <div className="flex items-start gap-3">
          <span className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
            <Timer className="size-5" aria-hidden />
          </span>
          <div>
            <p className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
              Temps gagné par réclamation
              <span className="inline-flex items-center gap-1 rounded-full border border-accent-foreground/25 bg-accent px-2 py-0.5 text-[11px] font-semibold text-accent-foreground uppercase">
                <FlaskConical className="size-3" aria-hidden />estimation
              </span>
            </p>
            <p className="text-2xl font-semibold tabular-nums">
              ≈ {(estimate.saved_s / 60).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} min
              <span className="ml-2 text-sm font-normal text-muted-foreground">
                ({estimate.saved_s} s, {Math.round(estimate.saved_ratio * 100)} %)
              </span>
            </p>
            <p className="text-xs text-muted-foreground">
              fourchette {estimate.saved_low_s} à {estimate.saved_high_s} s
            </p>
          </div>
        </div>
        <p className="max-w-2xl flex-1 text-xs leading-relaxed text-muted-foreground">
          Référence manuelle {estimate.manual_measured
            ? `mesurée : médiane de ${estimate.manual_n} cas chronométrés (${estimate.manual_low_s} à ${estimate.manual_high_s} s)`
            : `supposée, non mesurée : ${estimate.manual_s} s (${estimate.manual_low_s} à ${estimate.manual_high_s} s)`}
          {" "}moins la durée médiane de validation mesurée ({estimate.review_median_s} s). Échantillon de démonstration :
          à confirmer par des chronométrages réels.
        </p>
      </CardContent>
    </Card>
  );
}

function F1Tile({ field, value, llm, classifier }: { field: string; value: number; llm?: number; classifier?: number }) {
  const ok = value >= TARGET;
  return (
    <Card className={cn("gap-0 border-l-4 py-4", ok ? "border-l-success" : "border-l-ocre")}>
      <CardContent>
        <div className="flex items-center justify-between">
          <p className="text-sm font-medium">{FIELD_NAMES[field]}</p>
          <span className={cn("inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium",
            ok ? "bg-success-soft text-success-ink" : "bg-warning-soft text-warning-ink")}>
            {ok ? <CheckCircle2 className="size-3" aria-hidden /> : <TriangleAlert className="size-3" aria-hidden />}
            {ok ? "Cible atteinte" : "Sous la cible"}
          </span>
        </div>
        <p className="mt-2 text-3xl font-semibold tabular-nums">{value.toFixed(3)}</p>
        <div className="relative mt-2 h-1.5 rounded-full bg-muted" role="meter" aria-valuenow={value} aria-valuemin={0}
          aria-valuemax={1} aria-label={`F1 ${FIELD_NAMES[field]} ${value.toFixed(3)}, cible ${TARGET}`}>
          <div className={cn("h-full rounded-full", ok ? "bg-success" : "bg-ocre")} style={{ width: `${value * 100}%` }} />
          <span className="absolute -top-1 h-3.5 w-0.5 bg-foreground" style={{ left: `${TARGET * 100}%` }} aria-hidden />
        </div>
        <p className="mt-2 text-xs text-muted-foreground">
          LLM seul {llm?.toFixed(3) ?? "—"} · classifieur seul {classifier?.toFixed(3) ?? "—"}
        </p>
      </CardContent>
    </Card>
  );
}

function DashboardSkeleton() {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Chargement des indicateurs">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-24 rounded-xl" />)}</div>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-36 rounded-xl" />)}</div>
      <Skeleton className="h-80 rounded-xl" />
    </div>
  );
}

export default function DashboardPage() {
  const [kpi, setKpi] = useState<Kpi | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    api<Kpi>("kpi").then((k) => { setKpi(k); setError(""); }).catch((e) => setError(e.message));
  }, [attempt]);

  const header = (
    <PageHeader icon={LayoutDashboard} title="Tableau de bord"
      description="Activité de la base (historique synthétique compris) et scores de l'évaluation hors ligne." />
  );
  if (error) return <>{header}<ErrorState message={error} onRetry={() => setAttempt((a) => a + 1)} /></>;
  if (!kpi) return <>{header}<DashboardSkeleton /></>;

  const reviews = kpi.reviews;
  const total = Object.values(kpi.by_status).reduce((a, b) => a + b, 0);
  const gold = kpi.classification_gold;
  const inv = kpi.investigation;
  const byLanguage = gold?.f1_by_language
    ? Object.keys(LANGUAGE_NAMES).map((lang) => ({
      language: LANGUAGE_NAMES[lang],
      ...Object.fromEntries(Object.entries(gold.f1_by_language!).map(([field, values]) => [field, values[lang]])),
    }))
    : null;
  const themeLabel = (k: string) => (k === "null" ? "Non classé" : label(k));

  return (
    <>
      {header}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat icon={FileStack} title="Réclamations" value={String(total)} hint={`dont ${kpi.by_status.historique ?? 0} d'historique synthétique`} />
        <Stat icon={Hourglass} title="En attente de validation" value={String(kpi.pending)} tone={kpi.pending > 0 ? "warn" : "ok"} />
        <Stat icon={PenLine} title="Brouillons acceptés tels quels"
          value={kpi.draft_acceptance_rate != null ? `${Math.round(kpi.draft_acceptance_rate * 100)} %` : "—"}
          hint={`${reviews.accepted} acceptés, ${reviews.edited} modifiés, ${reviews.rejected} rejetés`} />
        <Stat icon={Clock} title="Durée médiane de validation"
          value={reviews.median_duration_s != null ? `${Math.round(reviews.median_duration_s)} s` : "—"}
          hint="de l'ouverture du dossier à la décision" />
      </div>
      {kpi.time_saved && <div className="mt-4"><TimeSavedCard estimate={kpi.time_saved} /></div>}

      {gold && (
        <section className="mt-8" aria-labelledby="f1-title">
          <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
            <h2 id="f1-title" className="flex items-center gap-2 text-lg font-semibold"><Target className="size-5 text-primary" aria-hidden />Classification : F1 macro sur le gold</h2>
            <p className="text-xs text-muted-foreground">
              {gold.n} cas, cible {TARGET}, système hybride. Gold vérifié avec l&apos;assistance d&apos;un LLM
              (2 corrections d&apos;urgence : R-0008, R-0204).
            </p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {Object.keys(FIELD_NAMES).map((field) => (
              <F1Tile key={field} field={field} value={gold.f1.hybrid?.[field] ?? 0}
                llm={gold.f1.llm?.[field]} classifier={gold.f1.classifier?.[field]} />
            ))}
          </div>
        </section>
      )}

      <div className="mt-6 grid items-start gap-4 xl:grid-cols-[1.5fr_1fr]">
        {byLanguage && (
          <Card>
            <CardHeader>
              <CardTitle>F1 hybride par langue</CardTitle>
              <CardDescription>Effectifs faibles en darija (une douzaine de cas par écriture) : un cas déplace nettement le score.</CardDescription>
            </CardHeader>
            <CardContent><F1ByLanguage data={byLanguage} target={TARGET} /></CardContent>
          </Card>
        )}
        {inv && (
          <div className="grid gap-4">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2"><BookOpenText className="size-4 text-primary" aria-hidden />Recherche d&apos;articles</CardTitle>
                <CardDescription>Rappel sur le jeu de test : l&apos;article attendu est-il parmi les k premiers ?</CardDescription>
              </CardHeader>
              <CardContent>
                <dl className="grid grid-cols-3 gap-3">
                  {Object.entries(inv.rag_recall.test ?? {}).map(([k, v]) => (
                    <div key={k} className="rounded-lg bg-muted px-3 py-2">
                      <dt className="text-xs text-muted-foreground">Rappel@{k}</dt>
                      <dd className="text-xl font-semibold tabular-nums">{Math.round(v * 100)} %</dd>
                    </div>
                  ))}
                </dl>
              </CardContent>
            </Card>
            {inv.duplicates.test && (
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2"><Copy className="size-4 text-primary" aria-hidden />Détection de doublons</CardTitle>
                  <CardDescription>Jeu de test. Un doublon est proposé à l&apos;agent, jamais fusionné automatiquement.</CardDescription>
                </CardHeader>
                <CardContent>
                  <dl className="grid grid-cols-3 gap-3">
                    {[["Précision", `${Math.round(inv.duplicates.test.precision * 100)} %`],
                      ["Rappel", `${Math.round(inv.duplicates.test.recall * 100)} %`],
                      ["F1", inv.duplicates.test.f1.toFixed(2)]].map(([k, v]) => (
                      <div key={k} className="rounded-lg bg-muted px-3 py-2">
                        <dt className="text-xs text-muted-foreground">{k}</dt>
                        <dd className="text-xl font-semibold tabular-nums">{v}</dd>
                      </div>
                    ))}
                  </dl>
                </CardContent>
              </Card>
            )}
          </div>
        )}
      </div>

      <div className="mt-6 grid items-start gap-4 xl:grid-cols-[1.5fr_1fr]">
        <Card>
          <CardHeader>
            <CardTitle>Répartition des réclamations</CardTitle>
            <CardDescription>Dernier classement connu de chaque dossier (humain s&apos;il existe).</CardDescription>
          </CardHeader>
          <CardContent>
            <Tabs defaultValue="theme">
              <TabsList className="mb-4">
                <TabsTrigger value="theme">Thème</TabsTrigger>
                <TabsTrigger value="language">Langue</TabsTrigger>
                <TabsTrigger value="commune">Commune</TabsTrigger>
                <TabsTrigger value="status">Statut</TabsTrigger>
              </TabsList>
              <TabsContent value="theme">
                <HorizontalBars data={Object.entries(kpi.by_theme).map(([k, v]) => ({ name: themeLabel(k), value: v, color: THEME_COLORS[k] ?? "#8a948f" }))} />
              </TabsContent>
              <TabsContent value="language">
                <HorizontalBars data={Object.entries(kpi.by_language).map(([k, v]) => ({ name: LANGUAGE_NAMES[k] ?? k, value: v }))} />
              </TabsContent>
              <TabsContent value="commune">
                <HorizontalBars data={Object.entries(kpi.by_commune).map(([k, v]) => ({ name: k === "null" ? "Inconnue" : k, value: v }))} />
              </TabsContent>
              <TabsContent value="status">
                <HorizontalBars data={Object.entries(kpi.by_status).map(([k, v]) => ({ name: STATUS_NAMES[k] ?? k, value: v }))} />
              </TabsContent>
            </Tabs>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Corrections humaines par champ</CardTitle>
            <CardDescription>Chaque correction est réutilisée comme exemple par le Trieur.</CardDescription>
          </CardHeader>
          <CardContent>
            {Object.keys(kpi.corrections_by_field).length
              ? <HorizontalBars data={Object.entries(kpi.corrections_by_field).map(([k, v]) => ({ name: FIELD_NAMES[k] ?? k, value: v }))} color="#b98535" />
              : <p className="text-sm text-muted-foreground">Aucune correction pour l&apos;instant.</p>}
          </CardContent>
        </Card>
      </div>
    </>
  );
}

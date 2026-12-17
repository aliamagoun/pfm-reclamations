"use client";

import { useEffect, useState } from "react";
import { BarList } from "@/components/bar-list";
import { api } from "@/lib/api";
import { LANGUAGE_NAMES, STATUS_NAMES, label } from "@/lib/format";
import { Alert, Card, PageTitle } from "@/components/ui";

interface Kpi {
  by_status: Record<string, number>;
  by_language: Record<string, number>;
  by_theme: Record<string, number>;
  by_commune: Record<string, number>;
  reviews: { total: number; accepted: number; edited: number; rejected: number; mean_duration_s: number | null };
  corrections_by_field: Record<string, number>;
  pending: number;
  draft_acceptance_rate?: number;
  classification_gold?: { n: number; f1: Record<string, Record<string, number>> };
  investigation?: {
    rag_recall: Record<string, Record<string, number>>;
    duplicates: Record<string, { precision: number; recall: number; f1: number }>;
    signal_matching?: Record<string, unknown>;
  };
}

const TARGET = 0.85;
const SYSTEMS: Record<string, string> = { llm: "LLM seul", classifier: "Classifieur seul", hybrid: "Hybride" };
const FIELD_NAMES: Record<string, string> = { theme: "Thème", urgency: "Urgence", service: "Service", sentiment: "Sentiment" };

function Stat({ label: title, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4">
      <div className="text-xs uppercase tracking-wide text-slate-500">{title}</div>
      <div className="mt-1 text-3xl font-semibold tabular-nums text-slate-900">{value}</div>
      {hint && <div className="mt-1 text-xs text-slate-500">{hint}</div>}
    </div>
  );
}

export default function DashboardPage() {
  const [kpi, setKpi] = useState<Kpi | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Kpi>("kpi").then(setKpi).catch((e) => setError(e.message));
  }, []);

  if (error) return <Alert tone="error">{error}</Alert>;
  if (!kpi) return <p className="text-sm text-slate-500">Chargement…</p>;
  const reviews = kpi.reviews;
  const total = Object.values(kpi.by_status).reduce((a, b) => a + b, 0);
  const gold = kpi.classification_gold;
  const inv = kpi.investigation;

  return (
    <>
      <PageTitle subtitle="Activité de la base (historique synthétique compris) et scores de l'évaluation hors ligne.">
        Tableau de bord
      </PageTitle>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Réclamations" value={String(total)} hint={`dont ${kpi.by_status.historique ?? 0} d'historique synthétique`} />
        <Stat label="En attente de validation" value={String(kpi.pending)} />
        <Stat label="Brouillons acceptés tels quels" value={kpi.draft_acceptance_rate != null ? `${Math.round(kpi.draft_acceptance_rate * 100)} %` : "—"}
          hint={`${reviews.accepted} acceptés, ${reviews.edited} modifiés, ${reviews.rejected} rejetés sur ${reviews.total} décisions`} />
        <Stat label="Durée moyenne de validation" value={reviews.mean_duration_s != null ? `${Math.round(reviews.mean_duration_s)} s` : "—"}
          hint="mesurée de l'ouverture du dossier à la décision" />
      </div>

      {gold && (
        <Card className="mt-6" title={`Classification : F1 macro sur le gold (${gold.n} cas, cible ${TARGET})`}>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <caption className="sr-only">F1 macro par champ et par système</caption>
              <thead>
                <tr className="text-left text-slate-500">
                  <th className="py-1 font-medium">Champ</th>
                  {Object.values(SYSTEMS).map((s) => <th key={s} className="py-1 text-right font-medium">{s}</th>)}
                </tr>
              </thead>
              <tbody>
                {Object.keys(FIELD_NAMES).map((field) => (
                  <tr key={field} className="border-t border-slate-100">
                    <td className="py-1.5">{FIELD_NAMES[field]}</td>
                    {Object.keys(SYSTEMS).map((system) => {
                      const value = gold.f1[system]?.[field];
                      const ok = value != null && value >= TARGET;
                      return (
                        <td key={system} className={`py-1.5 text-right tabular-nums ${system === "hybrid" ? "font-semibold" : ""}`}>
                          {value != null ? value.toFixed(3) : "—"}
                          {system === "hybrid" && <span className={`ml-2 text-xs ${ok ? "text-emerald-700" : "text-slate-500"}`}>{ok ? "✓ cible atteinte" : "sous la cible"}</span>}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-2 text-xs text-slate-500">
            Gold vérifié avec l&apos;assistance d&apos;un LLM, contrôlé par l&apos;équipe sur 20 cas ; jamais utilisé pour le réglage.
            Détail et intervalles de confiance : evaluation/reports/classification_gold.md.
          </p>
        </Card>
      )}

      {inv && (
        <div className="mt-6 grid gap-4 lg:grid-cols-2">
          <Card title="Recherche d'articles (rappel sur test)">
            <div className="grid grid-cols-3 gap-3">
              {Object.entries(inv.rag_recall.test ?? {}).map(([k, v]) => (
                <Stat key={k} label={`Rappel@${k}`} value={`${Math.round(v * 100)} %`} />
              ))}
            </div>
          </Card>
          <Card title="Détection de doublons (test)">
            {inv.duplicates.test && (
              <div className="grid grid-cols-3 gap-3">
                <Stat label="Précision" value={`${Math.round(inv.duplicates.test.precision * 100)} %`} />
                <Stat label="Rappel" value={`${Math.round(inv.duplicates.test.recall * 100)} %`} />
                <Stat label="F1" value={inv.duplicates.test.f1.toFixed(2)} />
              </div>
            )}
            <p className="mt-2 text-xs text-slate-500">Précision modeste : un doublon est proposé à l&apos;agent, jamais fusionné automatiquement.</p>
          </Card>
        </div>
      )}

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Card title="Par thème"><BarList data={kpi.by_theme} labelOf={(k) => (k === "null" ? "Non classé" : label(k))} /></Card>
        <Card title="Par commune"><BarList data={kpi.by_commune} /></Card>
        <Card title="Par langue"><BarList data={kpi.by_language} labelOf={(k) => LANGUAGE_NAMES[k] ?? k} /></Card>
        <Card title="Par statut"><BarList data={kpi.by_status} labelOf={(k) => STATUS_NAMES[k] ?? k} /></Card>
        <Card title="Corrections humaines par champ">
          {Object.keys(kpi.corrections_by_field).length
            ? <BarList data={kpi.corrections_by_field} labelOf={(k) => FIELD_NAMES[k] ?? k} />
            : <p className="text-sm text-slate-500">Aucune correction.</p>}
          <p className="mt-2 text-xs text-slate-500">Chaque correction est réutilisée comme exemple par le Trieur.</p>
        </Card>
      </div>
    </>
  );
}

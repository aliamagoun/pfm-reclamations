"use client";

import Link from "next/link";
import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import { LANGUAGE_NAMES, STATUS_NAMES, THEME_COLORS, date, label, percent } from "@/lib/format";
import { FIELDS, type ComplaintDetail, type Field, type QueueItem, type Taxonomy } from "@/lib/types";
import { Alert, Card, PageTitle, UrgencyBadge } from "@/components/ui";

const FIELD_NAMES: Record<Field, string> = {
  theme: "Thème", urgency: "Urgence", service: "Service", sentiment: "Sentiment",
};

function QueueList({ items, selected, onSelect }: {
  items: QueueItem[]; selected: string | null; onSelect: (id: string) => void;
}) {
  if (!items.length) {
    return <p className="text-sm text-slate-500">Aucun dossier en attente de validation.</p>;
  }
  return (
    <ul className="space-y-1.5">
      {items.map((item) => (
        <li key={item.id}>
          <button onClick={() => onSelect(item.id)} aria-current={selected === item.id}
            className={`w-full rounded-md border px-3 py-2 text-left text-sm transition ${selected === item.id
              ? "border-slate-800 bg-slate-50" : "border-slate-200 bg-white hover:border-slate-400"}`}>
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-xs">{item.id}</span>
              <UrgencyBadge value={item.urgency} />
            </div>
            <div className="mt-1 flex items-center gap-2 text-xs text-slate-600">
              <span className="inline-block h-2.5 w-2.5 rounded-full"
                style={{ background: THEME_COLORS[item.theme ?? ""] ?? "#999" }} aria-hidden />
              {label(item.theme)} · {item.commune ?? "lieu inconnu"} · {LANGUAGE_NAMES[item.language] ?? item.language}
            </div>
            <div className="mt-0.5 text-xs text-slate-400">{date(item.created_at)}</div>
          </button>
        </li>
      ))}
    </ul>
  );
}

function Investigation({ detail }: { detail: ComplaintDetail }) {
  const inv = detail.investigation;
  if (!inv) return null;
  return (
    <Card title="Enquête">
      <div className="space-y-3 text-sm">
        {inv.duplicate_of ? (
          <Alert tone="warn">
            <strong>Doublon probable</strong> de{" "}
            <Link className="font-mono underline" href={`/audit?id=${inv.duplicate_of.id}`}>{inv.duplicate_of.id}</Link>
            {" "}: similarité {inv.duplicate_of.similarity.toFixed(2)},{" "}
            {inv.duplicate_of.distance_m != null ? `${Math.round(inv.duplicate_of.distance_m)} m` : "distance inconnue"},{" "}
            {Math.round(inv.duplicate_of.delta_h)} h d&apos;écart ({STATUS_NAMES[inv.duplicate_of.status] ?? inv.duplicate_of.status}).
            Rien n&apos;est fusionné automatiquement.
          </Alert>
        ) : <p className="text-slate-600">Aucun doublon détecté.</p>}
        {inv.signal && (
          <Alert tone="error">
            <strong>Signal faible</strong> : {inv.signal.count} réclamations « {label(inv.signal.theme)} » en
            2 jours à {inv.signal.commune} (habituellement {inv.signal.baseline.toFixed(1)}), score {inv.signal.score.toFixed(1)}.
          </Alert>
        )}
        <p className="text-slate-600">
          Historique : {inv.history_30d} réclamation(s) du même thème dans la commune sur les 30 jours précédents.
        </p>
        <div>
          <h3 className="mb-1 font-medium">Articles du règlement retrouvés</h3>
          <ul className="space-y-1">
            {inv.articles.map((article) => (
              <li key={article.article}>
                <details className="rounded border border-slate-200 px-2 py-1">
                  <summary className="cursor-pointer">
                    <span className="font-mono text-xs">{article.article}</span> {article.title}
                    <span className="ml-2 text-xs text-slate-400">score {article.score.toFixed(2)}</span>
                  </summary>
                  <p className="mt-1 text-slate-700">{article.content}</p>
                </details>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </Card>
  );
}

function ReviewPanel({ detail, taxonomy, onDone }: {
  detail: ComplaintDetail; taxonomy: Taxonomy; onDone: (message: string) => void;
}) {
  const triage = detail.triage;
  const toConfirm = useMemo(() => triage?.to_confirm ?? [], [triage]);
  const predicted = triage?.labels ?? detail.labels;
  const originalBody = detail.draft?.body ?? "";
  const [labels, setLabels] = useState<Record<Field, string>>(() => {
    const initial = { ...predicted };
    for (const field of toConfirm) initial[field] = "";
    return initial;
  });
  const [body, setBody] = useState(originalBody);
  const [reason, setReason] = useState("");
  const [reviewer, setReviewer] = useState("agent-demo");
  const [openedAt] = useState(() => Date.now());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const edited = body.trim() !== originalBody.trim();
  const missing = FIELDS.filter((field) => !labels[field]);
  const words = body.trim() ? body.trim().split(/\s+/).length : 0;

  async function decide(action: "accept" | "edit" | "reject") {
    setError("");
    if (action === "reject" && !reason.trim()) {
      setError("Indiquez le motif du rejet.");
      return;
    }
    if (action !== "reject" && missing.length) {
      setError(`Choisissez une valeur pour : ${missing.map((f) => FIELD_NAMES[f]).join(", ")}.`);
      return;
    }
    if (action !== "reject" && !body.trim()) {
      setError("Rédigez la réponse avant de valider.");
      return;
    }
    const corrections = Object.fromEntries(
      FIELDS.filter((f) => labels[f] && (labels[f] !== predicted[f] || toConfirm.includes(f)))
        .map((f) => [f, labels[f]]));
    setBusy(true);
    try {
      await api(`complaints/${detail.id}/review`, {
        method: "POST",
        body: {
          action, corrections: action === "reject" ? {} : corrections,
          final_body: action === "edit" ? body : null,
          reason: reason.trim() || null,
          duration_s: Math.round((Date.now() - openedAt) / 1000),
          reviewer: reviewer.trim() || "agent",
        },
      });
      onDone(action === "reject" ? `Dossier ${detail.id} rejeté.` : `Réponse du dossier ${detail.id} validée.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Échec de l'enregistrement");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card title="Décision de l'agent">
      <div className="grid grid-cols-2 gap-3">
        {FIELDS.map((field) => {
          const changed = labels[field] && labels[field] !== predicted[field];
          return (
            <label key={field} className="text-sm">
              <span className="flex items-center gap-2 font-medium">
                {FIELD_NAMES[field]}
                {toConfirm.includes(field) && <span className="text-xs text-violet-700">à déterminer</span>}
                {changed && <span className="text-xs text-blue-700">corrigé</span>}
              </span>
              <select value={labels[field]} onChange={(e) => setLabels({ ...labels, [field]: e.target.value })}
                className={`mt-1 w-full rounded-md border px-2 py-1.5 ${!labels[field] ? "border-violet-400 bg-violet-50" : "border-slate-300"}`}>
                {!labels[field] && <option value="">— choisir —</option>}
                {taxonomy.labels[field].map((value) => <option key={value} value={value}>{label(value)}</option>)}
              </select>
              {triage && (
                <span className="mt-0.5 block text-xs text-slate-500">
                  {toConfirm.includes(field) ? `suggestion ${label(predicted[field])}, ` : ""}
                  confiance {percent(triage.confidence[field])}
                  {triage.disagreements.includes(field) ? " · désaccord LLM / classifieur" : ""}
                  {triage.overridden?.includes(field) ? " · LLM ignoré (injection)" : ""}
                </span>
              )}
            </label>
          );
        })}
      </div>

      <div className="mt-4">
        <div className="flex items-baseline justify-between">
          <label htmlFor="draft" className="text-sm font-medium">
            Réponse au citoyen {detail.draft ? `(brouillon v${detail.draft.version})` : "(aucun brouillon : à rédiger)"}
          </label>
          <span className="text-xs text-slate-500">{words} mots{edited ? " · modifiée" : ""}</span>
        </div>
        <textarea id="draft" dir="auto" value={body} onChange={(e) => setBody(e.target.value)} rows={11}
          className="mt-1 w-full rounded-md border border-slate-300 p-2 text-sm leading-relaxed" />
        {detail.draft && detail.draft.citations.length > 0 && (
          <p className="text-xs text-slate-500">Articles cités : {detail.draft.citations.join(", ")}</p>
        )}
        {!!detail.quality_issues?.length && (
          <Alert tone="warn">Contrôle qualité : {detail.quality_issues.join(" ; ")}</Alert>
        )}
      </div>

      <div className="mt-3 grid grid-cols-2 gap-3">
        <label className="text-sm">
          <span className="font-medium">Motif ou remarque</span> <span className="text-xs text-slate-500">(obligatoire pour un rejet)</span>
          <input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={500}
            className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5" />
        </label>
        <label className="text-sm">
          <span className="font-medium">Agent</span> <span className="text-xs text-slate-500">(pseudonyme, pas de nom réel)</span>
          <input value={reviewer} onChange={(e) => setReviewer(e.target.value)} maxLength={40}
            className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5" />
        </label>
      </div>

      {error && <div className="mt-3"><Alert tone="error">{error}</Alert></div>}

      <div className="mt-4 flex flex-wrap gap-2">
        <button disabled={busy} onClick={() => decide(edited ? "edit" : "accept")}
          className="rounded-md bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800 disabled:opacity-50">
          {edited ? "Valider la réponse modifiée" : "Accepter le brouillon"}
        </button>
        {edited && (
          <button disabled={busy} onClick={() => setBody(originalBody)}
            className="rounded-md border border-slate-300 px-4 py-2 text-sm hover:bg-slate-50">
            Revenir au brouillon
          </button>
        )}
        <button disabled={busy} onClick={() => decide("reject")}
          className="ml-auto rounded-md border border-red-300 px-4 py-2 text-sm text-red-800 hover:bg-red-50 disabled:opacity-50">
          Rejeter
        </button>
      </div>
      <p className="mt-2 text-xs text-slate-500">
        Rien n&apos;est envoyé au citoyen sans cette décision. Les corrections d&apos;étiquettes servent d&apos;exemples au Trieur pour les cas suivants.
      </p>
    </Card>
  );
}

function CaseView({ id, taxonomy, onDone }: { id: string; taxonomy: Taxonomy; onDone: (message: string) => void }) {
  const [detail, setDetail] = useState<ComplaintDetail | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    api<ComplaintDetail>(`complaints/${id}`)
      .then((d) => { if (!cancelled) setDetail(d); })
      .catch((e) => { if (!cancelled) setError(e.message); });
    return () => { cancelled = true; };
  }, [id]);

  if (error) return <Alert tone="error">{error}</Alert>;
  if (!detail) return <p className="text-sm text-slate-500">Chargement du dossier…</p>;
  const waiting = detail.waiting_for?.includes("human_review");

  return (
    <div className="space-y-4">
      <Card>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
          <span className="font-mono font-semibold">{detail.id}</span>
          <span>{STATUS_NAMES[detail.status] ?? detail.status}</span>
          <span>{date(detail.created_at)}</span>
          <span>{detail.commune ?? "Lieu non reconnu"}{detail.quartier ? `, ${detail.quartier}` : ""}</span>
          <span>{LANGUAGE_NAMES[detail.language] ?? detail.language}</span>
          <Link href={`/audit?id=${detail.id}`} className="ml-auto text-xs underline">Journal d&apos;audit</Link>
        </div>
        {detail.injection?.suspected && (
          <div className="mt-3">
            <Alert tone="error">
              <strong>Tentative d&apos;injection suspectée</strong> ({detail.injection.rules.join(", ")}) : aucun brouillon
              automatique, urgence et sentiment du LLM ignorés.
            </Alert>
          </div>
        )}
        <p dir="auto" className="mt-3 whitespace-pre-wrap rounded-md bg-slate-50 p-3 text-sm">{detail.text_masked}</p>
        <p className="mt-1 text-xs text-slate-500">
          Texte masqué avant tout traitement ([NOM], [TEL], [CIN], [EMAIL]) : le texte d&apos;origine n&apos;est conservé nulle part.
        </p>
        {!!detail.flags?.length && (
          <ul className="mt-3 flex flex-wrap gap-2">
            {detail.flags.map((flag) => (
              <li key={flag.code} title={flag.label}
                className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs text-amber-900 ring-1 ring-amber-300">
                <span className="font-mono">{flag.code}</span> {flag.label}
              </li>
            ))}
          </ul>
        )}
        {!!detail.route?.length && (
          <p className="mt-2 text-xs text-slate-500">Parcours du Superviseur : {detail.route.join(" → ")}</p>
        )}
      </Card>

      <div className="grid gap-4 xl:grid-cols-2">
        {waiting ? (
          <ReviewPanel key={detail.id} detail={detail} taxonomy={taxonomy} onDone={onDone} />
        ) : (
          <Card title="Décision">
            <p className="text-sm">Ce dossier n&apos;attend pas de validation ({STATUS_NAMES[detail.status] ?? detail.status}).</p>
            {detail.review && (
              <div className="mt-2 text-sm">
                <p>Décision : <strong>{detail.review.action}</strong>, {date(detail.review.created_at)}</p>
                {detail.review.reason && <p>Motif : {detail.review.reason}</p>}
                {detail.review.final_body && <p dir="auto" className="mt-2 whitespace-pre-wrap rounded bg-slate-50 p-2">{detail.review.final_body}</p>}
              </div>
            )}
          </Card>
        )}
        <Investigation detail={detail} />
      </div>
    </div>
  );
}

function ValidationPage() {
  const router = useRouter();
  const params = useSearchParams();
  const selected = params.get("id");
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [taxonomy, setTaxonomy] = useState<Taxonomy | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const refresh = useCallback(() => {
    api<QueueItem[]>("queue").then((items) => { setQueue(items); setError(""); })
      .catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    api<Taxonomy>("taxonomy").then(setTaxonomy).catch((e) => setError(e.message));
    refresh();
    const timer = setInterval(refresh, 15_000);
    return () => clearInterval(timer);
  }, [refresh]);

  function select(id: string | null) {
    setMessage("");
    router.replace(id ? `/validation?id=${id}` : "/validation", { scroll: false });
  }

  function done(text: string) {
    setMessage(text);
    refresh();
    router.replace("/validation", { scroll: false });
  }

  return (
    <>
      <PageTitle subtitle="Les dossiers à urgence haute apparaissent en premier. Chaque décision est journalisée.">
        File de validation ({queue.length})
      </PageTitle>
      {error && <div className="mb-4"><Alert tone="error">{error}</Alert></div>}
      {message && <div className="mb-4"><Alert tone="ok">{message}</Alert></div>}
      <div className="grid gap-6 lg:grid-cols-[18rem_1fr]">
        <aside><QueueList items={queue} selected={selected} onSelect={select} /></aside>
        <div>
          {selected && taxonomy
            ? <CaseView key={selected} id={selected} taxonomy={taxonomy} onDone={done} />
            : <p className="text-sm text-slate-500">Sélectionnez un dossier dans la file.</p>}
        </div>
      </div>
    </>
  );
}

export default function Page() {
  return <Suspense><ValidationPage /></Suspense>;
}

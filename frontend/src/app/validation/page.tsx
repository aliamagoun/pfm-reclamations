"use client";

import Link from "next/link";
import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  BookOpenText, Bot, CalendarClock, Check, CheckCircle2, ChevronRight, ClipboardCheck, Copy, FileSearch,
  History, Inbox, MapPin, PenLine, Radar, RefreshCw, RotateCcw, ScrollText, ShieldAlert, Sparkles,
  UserRound, XCircle, type LucideIcon,
} from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { STATUS_NAMES, date, label } from "@/lib/format";
import { FIELDS, type ComplaintDetail, type Field, type QueueItem, type Taxonomy } from "@/lib/types";
import {
  ConfidenceBar, EmptyState, ErrorState, FlagBadge, LanguageBadge, Notice, PageHeader, StatusBadge,
  ThemeDot, ThemeLabel, UrgencyBadge,
} from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

const FIELD_NAMES: Record<Field, string> = {
  theme: "Thème", urgency: "Urgence", service: "Service", sentiment: "Sentiment",
};

// Parcours du Superviseur : codes SUP-* traduits en étapes lisibles.
const STEPS: Record<string, { label: string; icon: LucideIcon; tone?: "warn" | "ok" | "error" }> = {
  "SUP-TRI": { label: "Trieur", icon: Sparkles },
  "SUP-ENQ": { label: "Enquêteur", icon: FileSearch },
  "SUP-RED": { label: "Rédacteur", icon: PenLine },
  "SUP-REV": { label: "Réécriture", icon: RotateCcw, tone: "warn" },
  "SUP-QOK": { label: "Contrôle qualité", icon: ClipboardCheck, tone: "ok" },
  "SUP-QKO": { label: "Contrôle : défauts", icon: ClipboardCheck, tone: "warn" },
  "SUP-INJ": { label: "Injection détectée", icon: ShieldAlert, tone: "error" },
};

function relative(value: string): string {
  const minutes = Math.round((Date.now() - new Date(value).getTime()) / 60000);
  if (minutes < 1) return "à l'instant";
  if (minutes < 60) return `il y a ${minutes} min`;
  if (minutes < 60 * 24) return `il y a ${Math.round(minutes / 60)} h`;
  return date(value, false);
}

/* ---------- File d'attente ---------- */

function QueueCard({ item, flags, selected, onSelect }: {
  item: QueueItem; flags?: { code: string; label: string }[]; selected: boolean; onSelect: () => void;
}) {
  return (
    <button onClick={onSelect} aria-current={selected}
      className={cn(
        "group w-full rounded-xl border bg-card p-3.5 text-left transition-all hover:border-primary/40 hover:shadow-sm",
        selected && "border-primary ring-2 ring-primary/15")}>
      <div className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <ThemeDot theme={item.theme} className="size-3" />
          <span className="truncate font-medium">{label(item.theme)}</span>
        </div>
        {/* FLAG-TBD : urgence à fixer par l'agent (injection suspectée). */}
        <UrgencyBadge value={item.urgency} pending={flags?.some((f) => f.code === "FLAG-TBD")} />
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
        <span className="inline-flex items-center gap-1"><MapPin className="size-3" aria-hidden />{item.commune ?? "Lieu inconnu"}</span>
        <span className="inline-flex items-center gap-1"><CalendarClock className="size-3" aria-hidden />{relative(item.created_at)}</span>
      </div>
      <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
        <LanguageBadge language={item.language} />
        {flags?.filter((f) => f.code !== "FLAG-URG").map((f) => (
          <FlagBadge key={f.code} code={f.code} />
        ))}
        <span className="ml-auto font-mono text-[11px] text-muted-foreground">{item.id}</span>
      </div>
    </button>
  );
}

function QueueSkeleton() {
  return (
    <div className="space-y-2.5" aria-hidden>
      {[0, 1, 2].map((i) => <Skeleton key={i} className="h-[108px] rounded-xl" />)}
    </div>
  );
}

function QueueOverview({ queue, flags }: {
  queue: QueueItem[]; flags: Record<string, { code: string; label: string }[]>;
}) {
  const counts = { haute: 0, moyenne: 0, faible: 0 } as Record<string, number>;
  for (const item of queue) {
    // Injection suspectée (FLAG-TBD) : urgence à déterminer, non comptée.
    if (flags[item.id]?.some((f) => f.code === "FLAG-TBD")) continue;
    counts[item.urgency ?? "faible"] = (counts[item.urgency ?? "faible"] ?? 0) + 1;
  }
  const oldest = queue.reduce<string | null>((o, i) => (!o || i.created_at < o ? i.created_at : o), null);
  const stats = [
    { label: "En attente", value: queue.length, className: "text-foreground" },
    { label: "Urgence haute", value: counts.haute, className: "text-danger-ink" },
    { label: "Moyenne", value: counts.moyenne, className: "text-warning-ink" },
    { label: "Faible", value: counts.faible, className: "text-muted-foreground" },
  ];
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Aperçu de la file</CardTitle>
          <CardDescription>
            {oldest ? `Dossier le plus ancien déposé ${relative(oldest)}.` : "Aucun dossier en attente."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {stats.map((s) => (
              <div key={s.label} className="rounded-lg bg-muted px-3 py-2.5">
                <dt className="text-xs text-muted-foreground">{s.label}</dt>
                <dd className={cn("text-2xl font-semibold tabular-nums", s.className)}>{s.value}</dd>
              </div>
            ))}
          </dl>
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle>Comment valider un dossier</CardTitle></CardHeader>
        <CardContent>
          <ol className="space-y-3 text-sm">
            {[
              ["Lire le texte masqué et les points d'attention", "Doublon, signal faible, confiance faible ou injection."],
              ["Vérifier les étiquettes", "Corriger le thème, l'urgence ou le service si besoin : les corrections servent d'exemples au Trieur."],
              ["Relire la réponse", "Vérifier en particulier l'article cité, puis accepter, modifier ou rejeter."],
            ].map(([title, text], i) => (
              <li key={title} className="flex gap-3">
                <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-primary text-xs font-semibold text-primary-foreground">{i + 1}</span>
                <span><span className="font-medium">{title}</span><br /><span className="text-muted-foreground">{text}</span></span>
              </li>
            ))}
          </ol>
        </CardContent>
      </Card>
    </div>
  );
}

/* ---------- Dossier ---------- */

function RouteTimeline({ route, waiting }: { route: string[]; waiting: boolean }) {
  const steps = route.filter((code) => STEPS[code]);
  return (
    <ol className="flex flex-wrap items-center gap-y-2 text-xs" aria-label="Parcours du Superviseur">
      {steps.map((code, i) => {
        const step = STEPS[code];
        const Icon = step.icon;
        return (
          <li key={`${code}-${i}`} className="flex items-center">
            <Tooltip>
              <TooltipTrigger asChild>
                <span tabIndex={0} className={cn("inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1",
                  step.tone === "ok" && "border-success-ink/25 bg-success-soft text-success-ink",
                  step.tone === "warn" && "border-warning-ink/25 bg-warning-soft text-warning-ink",
                  step.tone === "error" && "border-danger-ink/25 bg-danger-soft text-danger-ink",
                  !step.tone && "bg-card text-foreground")}>
                  <Icon className="size-3.5" aria-hidden />{step.label}
                </span>
              </TooltipTrigger>
              <TooltipContent><span className="font-mono">{code}</span></TooltipContent>
            </Tooltip>
            <ChevronRight className="mx-1 size-3.5 text-muted-foreground" aria-hidden />
          </li>
        );
      })}
      <li className={cn("inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-medium",
        waiting ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground")}>
        <UserRound className="size-3.5" aria-hidden /> Validation humaine
      </li>
    </ol>
  );
}

function InvestigationPanel({ detail }: { detail: ComplaintDetail }) {
  const inv = detail.investigation;
  if (!inv) return null;
  const cited = new Set(detail.draft?.citations.flatMap((c) => c.match(/[A-Z]{3}-\d+/g) ?? []) ?? []);
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><FileSearch className="size-4 text-primary" aria-hidden />Enquête</CardTitle>
        <CardDescription>Ce que l&apos;Enquêteur a trouvé pour ce dossier.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        {inv.duplicate_of ? (
          <Notice tone="warn" icon={Copy} title="Doublon probable">
            Proche de <Link className="font-mono underline" href={`/audit?id=${inv.duplicate_of.id}`}>{inv.duplicate_of.id}</Link>
            {" "}: similarité {inv.duplicate_of.similarity.toFixed(2)},{" "}
            {inv.duplicate_of.distance_m != null ? `${Math.round(inv.duplicate_of.distance_m)} m` : "distance inconnue"},{" "}
            {Math.round(inv.duplicate_of.delta_h)} h d&apos;écart ({STATUS_NAMES[inv.duplicate_of.status] ?? inv.duplicate_of.status}).
            Rien n&apos;est fusionné automatiquement.
          </Notice>
        ) : (
          <p className="flex items-center gap-2 text-muted-foreground"><Check className="size-4 text-success" aria-hidden />Aucun doublon détecté.</p>
        )}
        {inv.signal && (
          <Notice tone="error" icon={Radar} title="Signal faible en cours">
            {inv.signal.count} réclamations « {label(inv.signal.theme)} » en 2 jours à {inv.signal.commune}
            {" "}(habituellement {inv.signal.baseline.toFixed(1)}), score {inv.signal.score.toFixed(1)}.
          </Notice>
        )}
        <p className="flex items-center gap-2 text-muted-foreground">
          <History className="size-4" aria-hidden />
          {inv.history_30d} réclamation(s) du même thème dans la commune sur les 30 jours précédents.
        </p>
        <div>
          <h3 className="mb-2 flex items-center gap-2 font-medium"><BookOpenText className="size-4 text-primary" aria-hidden />Articles du règlement</h3>
          <ul className="space-y-1.5">
            {inv.articles.map((article) => (
              <li key={article.article}>
                <details className="group rounded-lg border bg-card open:bg-muted/50">
                  <summary className="flex cursor-pointer list-none items-center gap-2 px-3 py-2 [&::-webkit-details-marker]:hidden">
                    <ChevronRight className="size-3.5 shrink-0 text-muted-foreground transition-transform group-open:rotate-90" aria-hidden />
                    <span className="font-mono text-xs font-semibold">{article.article}</span>
                    <span className="min-w-0 flex-1 truncate">{article.title}</span>
                    {cited.has(article.article) && <Badge className="bg-primary">cité</Badge>}
                    <span className="text-xs tabular-nums text-muted-foreground">{article.score.toFixed(2)}</span>
                  </summary>
                  <p className="px-3 pb-3 pl-8 text-muted-foreground">{article.content}</p>
                </details>
              </li>
            ))}
          </ul>
        </div>
      </CardContent>
    </Card>
  );
}

function ReviewPanel({ detail, taxonomy, onDone }: {
  detail: ComplaintDetail; taxonomy: Taxonomy; onDone: (id: string) => void;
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
  const [busy, setBusy] = useState<null | "accept" | "edit" | "reject">(null);
  const [error, setError] = useState("");

  const edited = body.trim() !== originalBody.trim();
  const missing = FIELDS.filter((field) => !labels[field]);
  const words = body.trim() ? body.trim().split(/\s+/).length : 0;
  const corrected = FIELDS.filter((f) => labels[f] && labels[f] !== predicted[f]);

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
    setBusy(action);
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
      const titles = { accept: "Brouillon accepté", edit: "Réponse modifiée validée", reject: "Dossier rejeté" };
      toast.success(titles[action], {
        description: `${detail.id}${corrections && Object.keys(corrections).length && action !== "reject"
          ? ` · ${Object.keys(corrections).length} correction(s) enregistrée(s)` : ""}`,
      });
      onDone(detail.id);
    } catch (e) {
      const message = e instanceof Error ? e.message : "Échec de l'enregistrement";
      setError(message);
      toast.error("Décision non enregistrée", { description: message });
    } finally {
      setBusy(null);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2"><UserRound className="size-4 text-primary" aria-hidden />Décision de l&apos;agent</CardTitle>
        <CardDescription>Rien n&apos;est envoyé au citoyen sans cette décision.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        <fieldset>
          <legend className="mb-3 text-sm font-medium">Classement proposé par le Trieur</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            {FIELDS.map((field) => {
              const pending = toConfirm.includes(field);
              const notes = [
                triage?.disagreements.includes(field) ? "Le LLM et le classifieur ne proposent pas la même valeur." : "",
                triage?.overridden?.includes(field) ? "Proposition du LLM ignorée (injection suspectée) : classifieur seul." : "",
                pending ? `Suggestion du classifieur : ${label(predicted[field])}.` : "",
              ].filter(Boolean);
              return (
                <div key={field}>
                  <div className="mb-1.5 flex items-center gap-2">
                    <Label htmlFor={`field-${field}`}>{FIELD_NAMES[field]}</Label>
                    {pending && <Badge variant="outline" className="border-violet-700/30 bg-violet-50 text-violet-800">à déterminer</Badge>}
                    {corrected.includes(field) && <Badge variant="outline" className="border-info-ink/30 bg-info-soft text-info-ink">corrigé</Badge>}
                  </div>
                  <Select value={labels[field]} onValueChange={(value) => setLabels({ ...labels, [field]: value })}>
                    <SelectTrigger id={`field-${field}`} className={cn("h-10 w-full bg-white", !labels[field] && "border-violet-700/50 bg-violet-50")}>
                      <SelectValue placeholder="— choisir —" />
                    </SelectTrigger>
                    <SelectContent>
                      {taxonomy.labels[field].map((value) => (
                        <SelectItem key={value} value={value}>
                          {field === "theme" ? <ThemeLabel theme={value} /> : label(value)}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  {triage && <ConfidenceBar value={triage.confidence[field]} notes={notes} />}
                </div>
              );
            })}
          </div>
        </fieldset>

        <div>
          <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
            <Label htmlFor="draft">
              Réponse au citoyen {detail.draft ? <span className="font-normal text-muted-foreground">(brouillon v{detail.draft.version})</span> : null}
            </Label>
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              {edited && <Badge variant="outline" className="border-info-ink/30 bg-info-soft text-info-ink">modifiée</Badge>}
              <span className={cn("tabular-nums", (words < 40 || words > 300) && words > 0 && "text-warning-ink")}>{words} mots</span>
            </div>
          </div>
          {!detail.draft && (
            <Notice tone="warn" className="mb-2">Aucun brouillon automatique pour ce dossier : rédigez la réponse.</Notice>
          )}
          <Textarea id="draft" dir="auto" value={body} onChange={(e) => setBody(e.target.value)}
            className="min-h-64 resize-y bg-white p-3.5 text-[15px] leading-relaxed" />
          <div className="mt-2 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
            {detail.draft && detail.draft.citations.length > 0 && <>
              <span>Articles cités :</span>
              {detail.draft.citations.map((c) => <Badge key={c} variant="secondary" className="font-mono">{c}</Badge>)}
            </>}
            <span className="ml-auto">Longueur attendue : 40 à 300 mots</span>
          </div>
          {!!detail.quality_issues?.length && (
            <Notice tone="warn" className="mt-2" title="Contrôle qualité">{detail.quality_issues.join(" ; ")}</Notice>
          )}
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="reason">Motif ou remarque <span className="font-normal text-muted-foreground">(obligatoire pour un rejet)</span></Label>
            <Input id="reason" value={reason} onChange={(e) => setReason(e.target.value)} maxLength={500} className="h-10 bg-white" />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="reviewer">Agent <span className="font-normal text-muted-foreground">(pseudonyme, pas de nom réel)</span></Label>
            <Input id="reviewer" value={reviewer} onChange={(e) => setReviewer(e.target.value)} maxLength={40} className="h-10 bg-white" />
          </div>
        </div>

        {error && <Notice tone="error">{error}</Notice>}

        <div className="flex flex-wrap items-center gap-2 border-t pt-4">
          <Tooltip>
            <TooltipTrigger asChild>
              <span tabIndex={edited ? 0 : -1}>
                <Button disabled={!!busy || edited || !detail.draft} onClick={() => decide("accept")}
                  className="h-10 bg-success px-4 text-white hover:bg-success/90">
                  <CheckCircle2 aria-hidden /> {busy === "accept" ? "Enregistrement…" : "Accepter le brouillon"}
                </Button>
              </span>
            </TooltipTrigger>
            {edited && <TooltipContent>Le texte a été modifié : utilisez « Valider la version modifiée ».</TooltipContent>}
          </Tooltip>
          <Button disabled={!!busy || !edited} onClick={() => decide("edit")} className="h-10 px-4">
            <PenLine aria-hidden /> {busy === "edit" ? "Enregistrement…" : "Valider la version modifiée"}
          </Button>
          {edited && detail.draft && (
            <Button variant="ghost" disabled={!!busy} onClick={() => setBody(originalBody)} className="h-10">
              <RotateCcw aria-hidden /> Revenir au brouillon
            </Button>
          )}
          <Button variant="outline" disabled={!!busy} onClick={() => decide("reject")}
            className="ml-auto h-10 border-destructive/40 px-4 text-destructive hover:bg-danger-soft hover:text-danger-ink">
            <XCircle aria-hidden /> {busy === "reject" ? "Enregistrement…" : "Rejeter"}
          </Button>
        </div>
        <p className="text-xs text-muted-foreground">
          Les corrections d&apos;étiquettes sont réutilisées comme exemples par le Trieur pour les dossiers suivants.
        </p>
      </CardContent>
    </Card>
  );
}

function CaseSkeleton() {
  return (
    <div className="space-y-4" aria-busy="true" aria-label="Chargement du dossier">
      <Skeleton className="h-44 rounded-xl" />
      <div className="grid gap-4 2xl:grid-cols-[1.4fr_1fr]">
        <Skeleton className="h-[520px] rounded-xl" />
        <Skeleton className="h-80 rounded-xl" />
      </div>
    </div>
  );
}

function CaseView({ id, taxonomy, onDone }: { id: string; taxonomy: Taxonomy; onDone: (id: string) => void }) {
  const [detail, setDetail] = useState<ComplaintDetail | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    api<ComplaintDetail>(`complaints/${id}`)
      .then((d) => { if (!cancelled) { setDetail(d); setError(""); } })
      .catch((e) => { if (!cancelled) setError(e.message); });
    return () => { cancelled = true; };
  }, [id, attempt]);

  if (error) return <ErrorState message={error} onRetry={() => setAttempt((a) => a + 1)} />;
  if (!detail) return <CaseSkeleton />;
  const waiting = !!detail.waiting_for?.includes("human_review");
  const pendingUrgency = detail.triage?.to_confirm?.includes("urgency");

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
            <h2 className="font-mono text-base font-semibold">{detail.id}</h2>
            <StatusBadge status={detail.status} />
            <UrgencyBadge value={detail.labels.urgency} pending={pendingUrgency} />
            <LanguageBadge language={detail.language} />
            <span className="inline-flex items-center gap-1 text-sm text-muted-foreground">
              <MapPin className="size-3.5" aria-hidden />{detail.commune ?? "Lieu non reconnu"}{detail.quartier ? `, ${detail.quartier}` : ""}
            </span>
            <span className="inline-flex items-center gap-1 text-sm text-muted-foreground">
              <CalendarClock className="size-3.5" aria-hidden />{date(detail.created_at)}
            </span>
            <Button asChild variant="ghost" size="sm" className="ml-auto">
              <Link href={`/audit?id=${detail.id}`}><ScrollText aria-hidden /> Journal d&apos;audit</Link>
            </Button>
          </div>

          {detail.injection?.suspected && (
            <Notice tone="error" icon={ShieldAlert} title="Tentative d'injection suspectée">
              Règles : {detail.injection.rules.join(", ")}. Aucun brouillon automatique ; urgence et sentiment proposés par le LLM ignorés.
            </Notice>
          )}

          <figure>
            <figcaption className="mb-1.5 text-xs font-medium tracking-wide text-muted-foreground uppercase">Texte reçu (masqué)</figcaption>
            <blockquote dir="auto" className="rounded-lg border-l-4 border-ocre bg-accent/50 px-4 py-3 whitespace-pre-wrap">
              {detail.text_masked}
            </blockquote>
            <p className="mt-1.5 text-xs text-muted-foreground">
              Données personnelles remplacées par [NOM], [TEL], [CIN], [EMAIL] avant tout traitement : le texte d&apos;origine n&apos;est conservé nulle part.
            </p>
          </figure>

          {(!!detail.flags?.length || !!detail.triage?.overridden?.length) && (
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="mr-1 text-xs font-medium text-muted-foreground">Points d&apos;attention</span>
              {/* Règle SEC-INJ du Trieur (journal d'audit) : champs du LLM ignorés, classifieur seul. */}
              {!!detail.triage?.overridden?.length && (
                <FlagBadge code="SEC-INJ" description={`Injection suspectée : ${detail.triage.overridden
                  .map((f) => FIELD_NAMES[f as Field] ?? f).join(" et ").toLowerCase()} du LLM ignorés (classifieur seul).`} />
              )}
              {detail.flags?.map((flag) => <FlagBadge key={flag.code} code={flag.code} description={flag.label} />)}
            </div>
          )}
          {!!detail.route?.length && (
            <div>
              <p className="mb-1.5 flex items-center gap-1.5 text-xs font-medium text-muted-foreground"><Bot className="size-3.5" aria-hidden />Parcours du Superviseur</p>
              <RouteTimeline route={detail.route} waiting={waiting} />
            </div>
          )}
        </CardContent>
      </Card>

      <div className="grid items-start gap-4 2xl:grid-cols-[1.4fr_1fr]">
        {waiting ? (
          <ReviewPanel key={detail.id} detail={detail} taxonomy={taxonomy} onDone={onDone} />
        ) : (
          <Card>
            <CardHeader>
              <CardTitle>Décision</CardTitle>
              <CardDescription>Ce dossier n&apos;attend pas de validation ({STATUS_NAMES[detail.status] ?? detail.status}).</CardDescription>
            </CardHeader>
            {detail.review && (
              <CardContent className="space-y-2 text-sm">
                <p>Décision : <strong>{detail.review.action}</strong>, {date(detail.review.created_at)}</p>
                {detail.review.reason && <p>Motif : {detail.review.reason}</p>}
                {detail.review.final_body && <p dir="auto" className="rounded-lg bg-muted p-3 whitespace-pre-wrap">{detail.review.final_body}</p>}
              </CardContent>
            )}
          </Card>
        )}
        <InvestigationPanel detail={detail} />
      </div>
    </div>
  );
}

/* ---------- Page ---------- */

function ValidationPage() {
  const router = useRouter();
  const params = useSearchParams();
  const selected = params.get("id");
  const [queue, setQueue] = useState<QueueItem[] | null>(null);
  const [flags, setFlags] = useState<Record<string, { code: string; label: string }[]>>({});
  const [taxonomy, setTaxonomy] = useState<Taxonomy | null>(null);
  const [error, setError] = useState("");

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

  // Points d'attention de chaque dossier de la file (détail chargé une fois, mis en cache).
  useEffect(() => {
    for (const item of (queue ?? []).slice(0, 20)) {
      if (flags[item.id]) continue;
      api<ComplaintDetail>(`complaints/${item.id}`)
        .then((d) => setFlags((f) => ({ ...f, [item.id]: d.flags ?? [] })))
        .catch(() => undefined);
    }
  }, [queue, flags]);

  function select(id: string | null) {
    router.replace(id ? `/validation?id=${id}` : "/validation", { scroll: false });
    // Sur mobile, la file précède le dossier : on fait défiler jusqu'au dossier ouvert.
    if (id && window.matchMedia("(max-width: 1023px)").matches) {
      document.getElementById("dossier")?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  function done() {
    refresh();
    router.replace("/validation", { scroll: false });
  }

  return (
    <>
      <PageHeader icon={Inbox} title="File de validation"
        description="Les dossiers à urgence haute apparaissent en premier. Chaque décision est enregistrée dans le journal d'audit."
        actions={
          <Button variant="outline" onClick={refresh} className="h-10 bg-white">
            <RefreshCw aria-hidden /> Actualiser
          </Button>
        } />
      {error && <div className="mb-4"><ErrorState message={error} onRetry={refresh} /></div>}
      <div className="grid items-start gap-6 lg:grid-cols-[21rem_1fr]">
        <aside aria-label="Dossiers en attente" className="lg:sticky lg:top-6">
          <div className="mb-2.5 flex items-center justify-between">
            <h2 className="text-sm font-semibold">En attente</h2>
            {queue && <Badge variant="secondary" className="tabular-nums">{queue.length}</Badge>}
          </div>
          {!queue ? <QueueSkeleton /> : queue.length === 0 ? (
            <EmptyState icon={CheckCircle2} title="File vide">Tous les dossiers ont été traités.</EmptyState>
          ) : (
            <div className="space-y-2.5 lg:max-h-[calc(100vh-12rem)] lg:overflow-y-auto lg:pr-1">
              {queue.map((item) => (
                <QueueCard key={item.id} item={item} flags={flags[item.id]} selected={selected === item.id}
                  onSelect={() => select(item.id)} />
              ))}
            </div>
          )}
        </aside>
        <section id="dossier" aria-label="Dossier sélectionné" className="min-w-0 scroll-mt-20">
          {selected && taxonomy
            ? <CaseView key={selected} id={selected} taxonomy={taxonomy} onDone={done} />
            : selected ? <CaseSkeleton /> : <QueueOverview queue={queue ?? []} flags={flags} />}
        </section>
      </div>
    </>
  );
}

export default function Page() {
  return <Suspense><ValidationPage /></Suspense>;
}

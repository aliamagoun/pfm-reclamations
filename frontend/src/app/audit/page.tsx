"use client";

import Link from "next/link";
import { Fragment, Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Bot, ChevronRight, Cog, Lock, LockOpen, ScrollText, Search, ShieldCheck, UserRound, Workflow, X,
  type LucideIcon,
} from "lucide-react";
import { api } from "@/lib/api";
import { date } from "@/lib/format";
import type { AuditEntry, AuditResponse } from "@/lib/types";
import { EmptyState, ErrorState, PageHeader } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { cn } from "@/lib/utils";

const ACTORS: Record<string, { label: string; icon: LucideIcon; className: string }> = {
  agent: { label: "Agent IA", icon: Bot, className: "border-info-ink/25 bg-info-soft text-info-ink" },
  superviseur: { label: "Superviseur", icon: Workflow, className: "border-violet-700/25 bg-violet-50 text-violet-800" },
  humain: { label: "Humain", icon: UserRound, className: "border-success-ink/25 bg-success-soft text-success-ink" },
  systeme: { label: "Système", icon: Cog, className: "border-border bg-secondary text-secondary-foreground" },
};

function actorType(actor: string): keyof typeof ACTORS {
  if (actor.startsWith("humain")) return "humain";
  if (actor === "superviseur") return "superviseur";
  if (["trieur", "enqueteur", "redacteur", "pretraitement"].includes(actor)) return "agent";
  return "systeme";
}

function ActorBadge({ actor }: { actor: string }) {
  const type = ACTORS[actorType(actor)];
  const Icon = type.icon;
  return (
    <Badge variant="outline" className={cn("gap-1", type.className)}>
      <Icon className="size-3" aria-hidden />{actor.replace("humain:", "")}
    </Badge>
  );
}

function EntryRow({ entry }: { entry: AuditEntry }) {
  const [open, setOpen] = useState(false);
  const hasPayload = !!entry.payload && Object.keys(entry.payload).length > 0;
  return (
    <Fragment>
      <TableRow className={cn(open && "bg-muted/60")}>
        <TableCell className="tabular-nums text-muted-foreground">{entry.seq}</TableCell>
        <TableCell className="whitespace-nowrap">{date(entry.ts)}</TableCell>
        <TableCell className="font-mono text-xs">
          {entry.complaint_id && <Link className="text-primary underline-offset-2 hover:underline" href={`/audit?id=${entry.complaint_id}`}>{entry.complaint_id}</Link>}
        </TableCell>
        <TableCell><ActorBadge actor={entry.actor} /></TableCell>
        <TableCell className="font-medium">{entry.action}</TableCell>
        <TableCell>
          <div className="flex flex-wrap gap-1">
            {entry.rule_codes?.map((code) => <Badge key={code} variant="secondary" className="font-mono text-[11px]">{code}</Badge>)}
          </div>
        </TableCell>
        <TableCell className="font-mono text-xs text-muted-foreground" title={entry.hash}>{entry.hash.slice(0, 10)}…</TableCell>
        <TableCell className="text-right">
          {hasPayload && (
            <Button variant="ghost" size="sm" onClick={() => setOpen(!open)} aria-expanded={open}
              aria-label={`${open ? "Masquer" : "Afficher"} les détails de l'entrée ${entry.seq}`}>
              <ChevronRight className={cn("transition-transform", open && "rotate-90")} aria-hidden /> Détails
            </Button>
          )}
        </TableCell>
      </TableRow>
      {open && hasPayload && (
        <TableRow className="bg-muted/60 hover:bg-muted/60">
          <TableCell colSpan={8} className="p-0">
            <dl className="grid gap-x-6 gap-y-2 px-6 py-4 text-sm sm:grid-cols-2 xl:grid-cols-3">
              {Object.entries(entry.payload!).map(([key, value]) => (
                <div key={key} className="min-w-0">
                  <dt className="text-xs font-medium text-muted-foreground">{key}</dt>
                  <dd dir="auto" className="mt-0.5 font-mono text-xs break-words whitespace-pre-wrap">
                    {typeof value === "object" ? JSON.stringify(value, null, 1) : String(value)}
                  </dd>
                </div>
              ))}
            </dl>
          </TableCell>
        </TableRow>
      )}
    </Fragment>
  );
}

function AuditView() {
  const params = useSearchParams();
  const router = useRouter();
  const id = params.get("id") ?? "";
  const [filter, setFilter] = useState(id);
  const [result, setResult] = useState<{ key: string; data: AuditResponse } | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  // Réponse affichée seulement si elle correspond au filtre courant (sinon : chargement).
  const key = `${id}|${attempt}`;
  const data = result?.key === key ? result.data : null;

  useEffect(() => {
    const query = new URLSearchParams({ limit: "200", ...(id ? { complaint_id: id } : {}) });
    api<AuditResponse>(`audit?${query}`).then((d) => { setResult({ key: `${id}|${attempt}`, data: d }); setError(""); })
      .catch((e) => setError(e.message));
  }, [id, attempt]);

  function apply(value: string) {
    router.replace(value.trim() ? `/audit?id=${encodeURIComponent(value.trim())}` : "/audit");
  }

  return (
    <>
      <PageHeader icon={ScrollText} title="Journal d'audit"
        description="Chaque étape (agents, règles du Superviseur, décision humaine) est enregistrée dans une chaîne SHA-256 : toute modification a posteriori est détectée." />

      {error && <div className="mb-4"><ErrorState message={error} onRetry={() => setAttempt((a) => a + 1)} /></div>}

      {!data && !error ? <Skeleton className="mb-4 h-20 rounded-xl" /> : data && (
        data.chain.intact ? (
          <div className="mb-4 flex flex-wrap items-center gap-4 rounded-xl border border-success-ink/25 bg-success-soft px-5 py-4 text-success-ink">
            <span className="flex size-11 items-center justify-center rounded-full bg-success text-white">
              <Lock className="size-5" aria-hidden />
            </span>
            <div>
              <p className="flex items-center gap-2 text-base font-semibold"><ShieldCheck className="size-4" aria-hidden />Chaîne intacte</p>
              <p className="text-sm">{data.chain.count} entrées vérifiées · dernier hash <span className="font-mono">{data.chain.last_hash?.slice(0, 16)}…</span></p>
            </div>
          </div>
        ) : (
          <div role="alert" className="mb-4 flex flex-wrap items-center gap-4 rounded-xl border border-danger-ink/25 bg-danger-soft px-5 py-4 text-danger-ink">
            <span className="flex size-11 items-center justify-center rounded-full bg-destructive text-white">
              <LockOpen className="size-5" aria-hidden />
            </span>
            <div>
              <p className="text-base font-semibold">Journal altéré</p>
              <p className="text-sm">{data.chain.problems.join(" ; ")}</p>
            </div>
          </div>
        )
      )}

      <Card className="gap-0 py-0">
        <CardContent className="flex flex-wrap items-center gap-3 border-b px-4 py-3">
          <form className="flex flex-1 flex-wrap items-center gap-2" onSubmit={(e) => { e.preventDefault(); apply(filter); }}>
            <label htmlFor="filter" className="sr-only">Identifiant du dossier</label>
            <div className="relative w-full max-w-xs">
              <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
              <Input id="filter" value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Filtrer par dossier : C-2026…"
                className="h-10 bg-white pl-9 font-mono text-sm" />
            </div>
            <Button type="submit" className="h-10">Filtrer</Button>
            {id && (
              <Button type="button" variant="ghost" className="h-10" onClick={() => { setFilter(""); apply(""); }}>
                <X aria-hidden /> Tout afficher
              </Button>
            )}
          </form>
          <ul className="flex flex-wrap gap-1.5" aria-label="Types d'acteurs">
            {Object.entries(ACTORS).map(([key, a]) => {
              const Icon = a.icon;
              return <li key={key}><Badge variant="outline" className={cn("gap-1", a.className)}><Icon className="size-3" aria-hidden />{a.label}</Badge></li>;
            })}
          </ul>
        </CardContent>
        {!data ? (
          <div className="space-y-2 p-4">{[0, 1, 2, 3, 4, 5].map((i) => <Skeleton key={i} className="h-9" />)}</div>
        ) : data.entries.length === 0 ? (
          <div className="p-6"><EmptyState icon={ScrollText} title="Aucune entrée">Aucune entrée pour ce dossier.</EmptyState></div>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-14">#</TableHead>
                <TableHead>Date</TableHead>
                <TableHead>Dossier</TableHead>
                <TableHead>Acteur</TableHead>
                <TableHead>Action</TableHead>
                <TableHead>Règles</TableHead>
                <TableHead>Hash</TableHead>
                <TableHead className="text-right"><span className="sr-only">Détails</span></TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.entries.map((entry) => <EntryRow key={entry.seq} entry={entry} />)}
            </TableBody>
          </Table>
        )}
      </Card>
    </>
  );
}

export default function AuditPage() {
  return <Suspense><AuditView /></Suspense>;
}

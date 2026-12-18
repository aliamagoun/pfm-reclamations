"use client";

import {
  AlertTriangle, CheckCircle2, CircleAlert, Copy, Info, Languages, MapPinOff, Radar, RefreshCw,
  ShieldAlert, Siren, type LucideIcon,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { LANGUAGE_NAMES, STATUS_NAMES, THEME_COLORS, label } from "@/lib/format";
import { cn } from "@/lib/utils";

export function PageHeader({ title, description, icon: Icon, actions }: {
  title: React.ReactNode; description?: React.ReactNode; icon?: LucideIcon; actions?: React.ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
      <div className="flex items-start gap-3">
        {Icon && (
          <span className="mt-0.5 flex size-10 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-foreground">
            <Icon className="size-5" aria-hidden />
          </span>
        )}
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">{title}</h1>
          {description && <p className="mt-1 max-w-3xl text-sm text-muted-foreground">{description}</p>}
        </div>
      </div>
      {actions}
    </div>
  );
}

const TONES = {
  info: { box: "border-info-ink/20 bg-info-soft text-info-ink", icon: Info },
  warn: { box: "border-warning-ink/25 bg-warning-soft text-warning-ink", icon: AlertTriangle },
  error: { box: "border-danger-ink/25 bg-danger-soft text-danger-ink", icon: CircleAlert },
  ok: { box: "border-success-ink/25 bg-success-soft text-success-ink", icon: CheckCircle2 },
} as const;

export function Notice({ tone = "info", title, children, icon, className }: {
  tone?: keyof typeof TONES; title?: React.ReactNode; children?: React.ReactNode;
  icon?: LucideIcon; className?: string;
}) {
  const Icon = icon ?? TONES[tone].icon;
  return (
    <div role={tone === "error" ? "alert" : "status"}
      className={cn("flex gap-3 rounded-lg border px-3.5 py-3 text-sm", TONES[tone].box, className)}>
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="min-w-0">
        {title && <p className="font-semibold">{title}</p>}
        {children && <div className={cn(title && "mt-0.5")}>{children}</div>}
      </div>
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <Notice tone="error" title="Impossible de charger les données">
      <p>{message}</p>
      {onRetry && (
        <Button variant="outline" size="sm" className="mt-2 bg-white" onClick={onRetry}>
          <RefreshCw aria-hidden /> Réessayer
        </Button>
      )}
    </Notice>
  );
}

export function EmptyState({ icon: Icon, title, children }: {
  icon: LucideIcon; title: string; children?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed bg-card px-6 py-10 text-center">
      <span className="flex size-12 items-center justify-center rounded-full bg-secondary text-primary">
        <Icon className="size-6" aria-hidden />
      </span>
      <p className="mt-3 font-medium">{title}</p>
      {children && <div className="mt-1 max-w-md text-sm text-muted-foreground">{children}</div>}
    </div>
  );
}

const URGENCY = {
  haute: "border-danger-ink/30 bg-danger-soft text-danger-ink",
  moyenne: "border-warning-ink/30 bg-warning-soft text-warning-ink",
  faible: "border-border bg-secondary text-secondary-foreground",
} as const;

export function UrgencyBadge({ value, pending = false }: { value: string | null; pending?: boolean }) {
  if (pending) {
    return <Badge variant="outline" className="border-violet-700/30 bg-violet-50 text-violet-800">Urgence à déterminer</Badge>;
  }
  if (!value) return null;
  return (
    <Badge variant="outline" className={cn("gap-1", URGENCY[value as keyof typeof URGENCY])}>
      {value === "haute" && <Siren className="size-3" aria-hidden />}
      {label(value)}
    </Badge>
  );
}

export function ThemeDot({ theme, className }: { theme: string | null; className?: string }) {
  return (
    <span aria-hidden className={cn("inline-block size-2.5 shrink-0 rounded-full ring-2 ring-white", className)}
      style={{ background: THEME_COLORS[theme ?? ""] ?? "#8a948f" }} />
  );
}

const LANGUAGE_SHORT: Record<string, string> = { fr: "FR", ar: "AR", darija_ar: "DA", darija_latn: "DL" };

export function LanguageBadge({ language }: { language: string }) {
  return (
    <Badge variant="outline" className="gap-1 font-normal text-muted-foreground" title={LANGUAGE_NAMES[language]}>
      <Languages className="size-3" aria-hidden />
      <span aria-hidden>{LANGUAGE_SHORT[language] ?? language}</span>
      <span className="sr-only">{LANGUAGE_NAMES[language] ?? language}</span>
    </Badge>
  );
}

const STATUS = {
  a_valider: "border-info-ink/25 bg-info-soft text-info-ink",
  validee: "border-success-ink/25 bg-success-soft text-success-ink",
  rejetee: "border-danger-ink/25 bg-danger-soft text-danger-ink",
  erreur: "border-danger-ink/25 bg-danger-soft text-danger-ink",
  en_traitement: "border-warning-ink/25 bg-warning-soft text-warning-ink",
} as const;

export function StatusBadge({ status }: { status: string }) {
  return (
    <Badge variant="outline" className={STATUS[status as keyof typeof STATUS] ?? "text-muted-foreground"}>
      {STATUS_NAMES[status] ?? status}
    </Badge>
  );
}

const FLAG_ICONS: Record<string, LucideIcon> = {
  "FLAG-CONF": CircleAlert, "FLAG-DUP": Copy, "FLAG-SIG": Radar, "FLAG-URG": Siren,
  "FLAG-GEO": MapPinOff, "FLAG-TBD": ShieldAlert, "SEC-INJ": ShieldAlert,
};

export function FlagBadge({ code, description }: { code: string; description?: string }) {
  const Icon = FLAG_ICONS[code] ?? Info;
  const badge = (
    <Badge variant="outline" className={cn("gap-1 font-mono text-[11px]", code.startsWith("SEC-")
      ? "border-danger-ink/25 bg-danger-soft text-danger-ink"
      : "border-warning-ink/25 bg-warning-soft text-warning-ink")}>
      <Icon className="size-3" aria-hidden /> {code.replace("FLAG-", "")}
    </Badge>
  );
  if (!description) return badge;
  return (
    <Tooltip>
      <TooltipTrigger asChild><span tabIndex={0} className="rounded-md">{badge}</span></TooltipTrigger>
      <TooltipContent>{description}</TooltipContent>
    </Tooltip>
  );
}

/** Confiance d'un champ : vert ≥ 70 %, orange ≥ 45 %, rouge en dessous. */
export function ConfidenceBar({ value, notes }: { value: number; notes: string[] }) {
  const pct = Math.round(value * 100);
  const tone = value >= 0.7 ? "bg-success" : value >= 0.45 ? "bg-ocre" : "bg-destructive";
  const word = value >= 0.7 ? "élevée" : value >= 0.45 ? "moyenne" : "faible";
  const bar = (
    <div className="mt-1.5 flex items-center gap-2" tabIndex={notes.length ? 0 : -1}>
      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted" role="meter" aria-valuenow={pct}
        aria-valuemin={0} aria-valuemax={100} aria-label={`Confiance ${pct} %, ${word}`}>
        <div className={cn("h-full rounded-full", tone)} style={{ width: `${pct}%` }} />
      </div>
      <span className="w-16 text-right text-xs tabular-nums text-muted-foreground">
        {pct} %{notes.length > 0 && <AlertTriangle className="ml-1 inline size-3 text-warning-ink" aria-hidden />}
      </span>
    </div>
  );
  if (!notes.length) return bar;
  return (
    <Tooltip>
      <TooltipTrigger asChild>{bar}</TooltipTrigger>
      <TooltipContent className="max-w-xs">{notes.join(" · ")}</TooltipContent>
    </Tooltip>
  );
}

export function ThemeLabel({ theme }: { theme: string | null }) {
  return <span className="inline-flex items-center gap-1.5"><ThemeDot theme={theme} />{label(theme)}</span>;
}

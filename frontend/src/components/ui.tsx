import { URGENCY_STYLES, label } from "@/lib/format";

export function Card({ title, children, className = "" }: {
  title?: React.ReactNode; children: React.ReactNode; className?: string;
}) {
  return (
    <section className={`rounded-lg border border-slate-200 bg-white p-4 ${className}`}>
      {title && <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">{title}</h2>}
      {children}
    </section>
  );
}

export function UrgencyBadge({ value, pending = false }: { value: string | null; pending?: boolean }) {
  if (pending) {
    return <span className="rounded px-2 py-0.5 text-xs font-medium ring-1 bg-violet-100 text-violet-800 ring-violet-300">À déterminer</span>;
  }
  if (!value) return null;
  return (
    <span className={`rounded px-2 py-0.5 text-xs font-medium ring-1 ${URGENCY_STYLES[value] ?? ""}`}>
      {label(value)}
    </span>
  );
}

export function Alert({ tone = "info", children }: { tone?: "info" | "warn" | "error" | "ok"; children: React.ReactNode }) {
  const styles = {
    info: "border-sky-200 bg-sky-50 text-sky-900",
    warn: "border-amber-300 bg-amber-50 text-amber-900",
    error: "border-red-300 bg-red-50 text-red-900",
    ok: "border-emerald-300 bg-emerald-50 text-emerald-900",
  }[tone];
  return <div role={tone === "error" ? "alert" : "status"} className={`rounded-md border px-3 py-2 text-sm ${styles}`}>{children}</div>;
}

export function PageTitle({ children, subtitle }: { children: React.ReactNode; subtitle?: React.ReactNode }) {
  return (
    <div className="mb-5">
      <h1 className="text-2xl font-semibold text-slate-900">{children}</h1>
      {subtitle && <p className="mt-1 text-sm text-slate-600">{subtitle}</p>}
    </div>
  );
}

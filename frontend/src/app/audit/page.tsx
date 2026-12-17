"use client";

import Link from "next/link";
import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import { date } from "@/lib/format";
import type { AuditResponse } from "@/lib/types";
import { Alert, PageTitle } from "@/components/ui";

function AuditView() {
  const params = useSearchParams();
  const router = useRouter();
  const id = params.get("id") ?? "";
  const [filter, setFilter] = useState(id);
  const [data, setData] = useState<AuditResponse | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const query = new URLSearchParams({ limit: "200", ...(id ? { complaint_id: id } : {}) });
    api<AuditResponse>(`audit?${query}`).then(setData).catch((e) => setError(e.message));
  }, [id]);

  return (
    <>
      <PageTitle subtitle="Chaque étape (agents, règles du Superviseur, décision humaine) est enregistrée dans une chaîne SHA-256 : toute modification a posteriori est détectée.">
        Journal d&apos;audit
      </PageTitle>
      <form className="mb-4 flex gap-2" onSubmit={(e) => {
        e.preventDefault();
        router.replace(filter.trim() ? `/audit?id=${encodeURIComponent(filter.trim())}` : "/audit");
      }}>
        <label htmlFor="filter" className="sr-only">Identifiant du dossier</label>
        <input id="filter" value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="C-20261013-…"
          className="w-64 rounded-md border border-slate-300 px-2 py-1.5 font-mono text-sm" />
        <button className="rounded-md bg-slate-800 px-3 py-1.5 text-sm text-white">Filtrer</button>
      </form>
      {error && <Alert tone="error">{error}</Alert>}
      {data && (
        <>
          <div className="mb-4">
            {data.chain.intact ? (
              <Alert tone="ok">
                Chaîne intacte : {data.chain.count} entrées vérifiées, dernier hash{" "}
                <span className="font-mono">{data.chain.last_hash?.slice(0, 16)}…</span>
              </Alert>
            ) : (
              <Alert tone="error">
                <strong>Journal altéré</strong> : {data.chain.problems.join(" ; ")}
              </Alert>
            )}
          </div>
          <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-left text-slate-500">
                <tr>
                  <th className="px-3 py-2 font-medium">#</th>
                  <th className="px-3 py-2 font-medium">Date</th>
                  <th className="px-3 py-2 font-medium">Dossier</th>
                  <th className="px-3 py-2 font-medium">Acteur</th>
                  <th className="px-3 py-2 font-medium">Action</th>
                  <th className="px-3 py-2 font-medium">Règles</th>
                  <th className="px-3 py-2 font-medium">Détails</th>
                  <th className="px-3 py-2 font-medium">Hash</th>
                </tr>
              </thead>
              <tbody>
                {data.entries.map((entry) => (
                  <tr key={entry.seq} className="border-t border-slate-100 align-top">
                    <td className="px-3 py-1.5 tabular-nums">{entry.seq}</td>
                    <td className="px-3 py-1.5 whitespace-nowrap">{date(entry.ts)}</td>
                    <td className="px-3 py-1.5 font-mono text-xs">
                      {entry.complaint_id && <Link className="underline" href={`/audit?id=${entry.complaint_id}`}>{entry.complaint_id}</Link>}
                    </td>
                    <td className="px-3 py-1.5">{entry.actor}</td>
                    <td className="px-3 py-1.5">{entry.action}</td>
                    <td className="px-3 py-1.5 font-mono text-xs">{entry.rule_codes?.join(" ")}</td>
                    <td className="px-3 py-1.5">
                      {entry.payload && Object.keys(entry.payload).length > 0 && (
                        <details>
                          <summary className="cursor-pointer text-xs text-slate-600">voir</summary>
                          <pre dir="auto" className="mt-1 max-w-md overflow-x-auto whitespace-pre-wrap text-xs">{JSON.stringify(entry.payload, null, 2)}</pre>
                        </details>
                      )}
                    </td>
                    <td className="px-3 py-1.5 font-mono text-xs text-slate-500">{entry.hash.slice(0, 10)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}

export default function AuditPage() {
  return <Suspense><AuditView /></Suspense>;
}

// Barres horizontales à une seule série (une teinte, pas de légende), valeur affichée en texte :
// lisible sans couleur et accessible au lecteur d'écran comme une liste.
export function BarList({ data, format = (v) => String(v), labelOf = (k) => k }: {
  data: Record<string, number>; format?: (v: number) => string; labelOf?: (k: string) => string;
}) {
  const entries = Object.entries(data).sort((a, b) => b[1] - a[1]);
  const max = Math.max(1, ...entries.map(([, v]) => v));
  return (
    <ul className="space-y-1.5">
      {entries.map(([key, value]) => (
        <li key={key} className="grid grid-cols-[9rem_1fr_3rem] items-center gap-2 text-sm" title={`${labelOf(key)} : ${format(value)}`}>
          <span className="truncate text-slate-700">{labelOf(key)}</span>
          <span className="h-3 rounded-r bg-slate-100" aria-hidden>
            <span className="block h-3 rounded-r" style={{ width: `${(value / max) * 100}%`, background: "#257de0" }} />
          </span>
          <span className="text-right tabular-nums text-slate-800">{format(value)}</span>
        </li>
      ))}
    </ul>
  );
}

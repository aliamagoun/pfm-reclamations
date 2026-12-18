"use client";

import {
  Bar, BarChart, CartesianGrid, Cell, LabelList, Legend, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";

// Une série par champ : palette validée (compétence dataviz, contrôles daltonisme réussis),
// distincte des couleurs de thème pour éviter toute confusion sur une même page.
export const FIELD_SERIES = [
  { key: "theme", name: "Thème", color: "#178a73" },
  { key: "urgency", name: "Urgence", color: "#b98535" },
  { key: "service", name: "Service", color: "#4f6fd1" },
  { key: "sentiment", name: "Sentiment", color: "#b0457f" },
];

const AXIS = { fontSize: 12, fill: "#52605b" };
const TOOLTIP = {
  contentStyle: { borderRadius: 8, border: "1px solid #dfe4e1", fontSize: 12, boxShadow: "0 4px 12px rgb(0 0 0 / 0.08)" },
  cursor: { fill: "rgba(15, 92, 77, 0.06)" },
};

/** Barres horizontales, une seule série (une teinte, ou la couleur d'identité de chaque catégorie). */
export function HorizontalBars({ data, color = "#0f5c4d", height }: {
  data: { name: string; value: number; color?: string }[]; color?: string; height?: number;
}) {
  const rows = [...data].sort((a, b) => b.value - a.value);
  return (
    <ResponsiveContainer width="100%" height={height ?? Math.max(160, rows.length * 34 + 20)}>
      <BarChart data={rows} layout="vertical" margin={{ top: 0, right: 40, bottom: 0, left: 0 }} barCategoryGap={6}>
        <XAxis type="number" hide />
        <YAxis type="category" dataKey="name" width={130} tick={AXIS} axisLine={false} tickLine={false} />
        <Tooltip {...TOOLTIP} formatter={(v) => [v, "Réclamations"]} />
        <Bar dataKey="value" radius={[0, 4, 4, 0]} maxBarSize={22}>
          {rows.map((row) => <Cell key={row.name} fill={row.color ?? color} />)}
          <LabelList dataKey="value" position="right" style={{ fontSize: 12, fill: "#17211e" }} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

/** F1 hybride par langue et par champ, avec la cible en ligne de référence. */
export function F1ByLanguage({ data, target }: { data: Record<string, string | number>[]; target: number }) {
  return (
    <ResponsiveContainer width="100%" height={300}>
      <BarChart data={data} margin={{ top: 10, right: 10, bottom: 0, left: -10 }} barGap={2} barCategoryGap="22%">
        <CartesianGrid vertical={false} stroke="#e6eae8" />
        <XAxis dataKey="language" tick={AXIS} axisLine={false} tickLine={false} />
        <YAxis domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]} tick={AXIS} axisLine={false} tickLine={false} />
        <Tooltip {...TOOLTIP} formatter={(v, name) => [Number(v).toFixed(3), name]} />
        <Legend iconType="circle" iconSize={9} wrapperStyle={{ fontSize: 12 }}
          formatter={(value) => <span style={{ color: "#17211e" }}>{value}</span>} />
        <ReferenceLine y={target} stroke="#9f1c13" strokeDasharray="5 4"
          label={{ value: `cible ${target}`, position: "insideTopRight", fontSize: 11, fill: "#9f1c13" }} />
        {FIELD_SERIES.map((s) => (
          <Bar key={s.key} dataKey={s.key} name={s.name} fill={s.color} radius={[4, 4, 0, 0]} maxBarSize={22} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}

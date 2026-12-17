// Affichage : les valeurs de la taxonomie viennent du backend, seule la mise en forme est locale.

export function label(value: string | null | undefined): string {
  if (!value) return "—";
  const text = value.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export const LANGUAGE_NAMES: Record<string, string> = {
  fr: "Français", ar: "Arabe", darija_ar: "Darija (arabe)", darija_latn: "Darija (latin)",
};

export const STATUS_NAMES: Record<string, string> = {
  historique: "Historique", recue: "Reçue", en_traitement: "En traitement",
  a_valider: "À valider", validee: "Validée", rejetee: "Rejetée", erreur: "Erreur",
};

export function date(value: string | null | undefined, withTime = true): string {
  if (!value) return "—";
  return new Date(value).toLocaleString("fr-FR", withTime
    ? { dateStyle: "short", timeStyle: "short" } : { dateStyle: "medium" });
}

export function percent(value: number | null | undefined, digits = 0): string {
  return value == null ? "—" : `${(value * 100).toFixed(digits)} %`;
}

// Une couleur fixe par thème (palette catégorielle de référence validée, compétence dataviz),
// attribuée par sens. Sur la carte, 8 teintes ne se distinguent pas toutes deux à deux : le
// filtre par thème, la légende et le nom du thème dans chaque bulle complètent la couleur.
export const THEME_COLORS: Record<string, string> = {
  eau_assainissement: "#257de0", voirie: "#f47230", transport: "#00b894", eclairage_public: "#f2a600",
  nuisances: "#ee7fac", dechets: "#008a17", urbanisme: "#6a4ce2", administration: "#ec4647",
};

export const URGENCY_STYLES: Record<string, string> = {
  haute: "bg-red-100 text-red-800 ring-red-300",
  moyenne: "bg-amber-100 text-amber-800 ring-amber-300",
  faible: "bg-slate-100 text-slate-700 ring-slate-300",
};

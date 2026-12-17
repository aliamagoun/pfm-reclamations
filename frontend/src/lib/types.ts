// Structures renvoyées par l'API FastAPI (textes déjà masqués côté serveur).

export type Field = "theme" | "urgency" | "service" | "sentiment";
export const FIELDS: Field[] = ["theme", "urgency", "service", "sentiment"];
export type Labels = Record<Field, string>;

export interface Taxonomy {
  labels: Record<Field, string[]>;
  languages: string[];
  statuses: string[];
}

export interface QueueItem {
  id: string;
  created_at: string;
  commune: string | null;
  language: string;
  urgency: string | null;
  theme: string | null;
}

export interface Triage {
  labels: Labels;
  confidence: Record<Field, number>;
  disagreements: Field[];
  example_ids: string[];
  model: string;
  overridden?: Field[];
  to_confirm?: Field[];
}

export interface SimilarComplaint {
  id: string;
  similarity: number;
  distance_m: number | null;
  delta_h: number;
  status: string;
  theme: string | null;
}

export interface Signal {
  commune: string;
  theme: string;
  day: string;
  count: number;
  baseline: number;
  score: number;
  lat?: number;
  lon?: number;
}

export interface Investigation {
  articles: { article: string; title: string; content: string; score: number }[];
  duplicate_of: SimilarComplaint | null;
  similar: SimilarComplaint[];
  history_30d: number;
  signal: Signal | null;
}

export interface Review {
  action: "accept" | "edit" | "reject";
  final_body: string | null;
  reason: string | null;
  duration_s: number | null;
  created_at: string;
}

export interface ComplaintDetail {
  id: string;
  status: string;
  created_at: string;
  channel: string;
  language: string;
  commune: string | null;
  quartier: string | null;
  lat: number | null;
  lon: number | null;
  text_masked: string;
  injection_score: number | null;
  synthetic: boolean;
  labels: Labels;
  labels_source: string | null;
  review: Review | null;
  waiting_for?: string[];
  triage?: Triage | null;
  investigation?: Investigation | null;
  injection?: { score: number; suspected: boolean; rules: string[] } | null;
  draft?: { body: string; citations: string[]; version: number } | null;
  quality_issues?: string[];
  flags?: { code: string; label: string }[];
  route?: string[];
}

export interface MapPoint {
  id: string;
  lat: number;
  lon: number;
  commune: string;
  quartier: string | null;
  status: string;
  created_at: string;
  language: string;
  theme: string | null;
  urgency: string | null;
  is_duplicate: boolean;
}

export interface AuditEntry {
  seq: number;
  ts: string;
  complaint_id: string | null;
  actor: string;
  action: string;
  rule_codes: string[] | null;
  payload: Record<string, unknown> | null;
  hash: string;
}

export interface AuditResponse {
  entries: AuditEntry[];
  chain: { intact: boolean; count: number; last_hash: string | null; problems: string[] };
}

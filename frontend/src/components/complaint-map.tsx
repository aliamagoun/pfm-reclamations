"use client";

import { useEffect, useRef } from "react";
import type { Map as LeafletMap, LayerGroup } from "leaflet";
import "leaflet/dist/leaflet.css";
import { STATUS_NAMES, THEME_COLORS, date, label } from "@/lib/format";
import type { MapPoint, Signal } from "@/lib/types";

function escapeHtml(value: string): string {
  return value.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
}

// Carte Leaflet (tuiles OpenStreetMap). Chargée dynamiquement : Leaflet exige `window`.
export function ComplaintMap({ points, signals }: { points: MapPoint[]; signals: Signal[] }) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<LeafletMap | null>(null);
  const layer = useRef<LayerGroup | null>(null);
  const leaflet = useRef<typeof import("leaflet") | null>(null);

  useEffect(() => {
    let disposed = false;
    import("leaflet").then((L) => {
      if (disposed || !container.current || map.current) return;
      leaflet.current = L;
      map.current = L.map(container.current, { preferCanvas: true }).setView([32.4, -6.45], 8);
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 18, attribution: "&copy; contributeurs OpenStreetMap",
      }).addTo(map.current);
      layer.current = L.layerGroup().addTo(map.current);
      draw();
    });
    return () => {
      disposed = true;
      map.current?.remove();
      map.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function draw() {
    const L = leaflet.current;
    if (!L || !layer.current) return;
    layer.current.clearLayers();
    for (const signal of signals) {
      if (signal.lat == null || signal.lon == null) continue;
      L.circle([signal.lat, signal.lon], {
        radius: 2500, color: "#b91c1c", weight: 2, fillColor: "#ef4444", fillOpacity: 0.12, dashArray: "6 4",
      }).bindPopup(`<strong>Signal faible</strong><br>${escapeHtml(label(signal.theme))} à ${escapeHtml(signal.commune)}<br>`
        + `${signal.count} réclamations en 2 jours (habituel ${signal.baseline.toFixed(1)})<br>jour : ${escapeHtml(signal.day)}`)
        .addTo(layer.current);
    }
    for (const point of points) {
      // Léger décalage déterministe : les réclamations d'un même quartier partagent ses coordonnées.
      const seed = [...point.id].reduce((s, c) => (s * 31 + c.charCodeAt(0)) % 10007, 7);
      const lat = point.lat + ((seed % 100) - 50) * 0.00004;
      const lon = point.lon + ((Math.floor(seed / 100) % 100) - 50) * 0.00005;
      const recent = !point.id.startsWith("R-");
      L.circleMarker([lat, lon], {
        radius: recent ? 8 : 5, weight: recent ? 2 : 1, color: point.is_duplicate ? "#111" : "#fff",
        fillColor: THEME_COLORS[point.theme ?? ""] ?? "#999", fillOpacity: recent ? 0.95 : 0.7,
      }).bindPopup(
        `<strong>${escapeHtml(point.id)}</strong><br>${escapeHtml(label(point.theme))}, urgence ${escapeHtml(label(point.urgency))}<br>`
        + `${escapeHtml(point.commune)}${point.quartier ? ", " + escapeHtml(point.quartier) : ""}<br>`
        + `${escapeHtml(date(point.created_at))} · ${escapeHtml(STATUS_NAMES[point.status] ?? point.status)}`
        + `${point.is_duplicate ? "<br>doublon probable" : ""}`
        + (recent ? `<br><a href="/validation?id=${encodeURIComponent(point.id)}">Ouvrir le dossier</a>` : ""),
      ).addTo(layer.current);
    }
  }

  useEffect(draw, [points, signals]);

  return <div ref={container} className="h-[600px] w-full rounded-lg border border-slate-200" role="region" aria-label="Carte des réclamations" />;
}

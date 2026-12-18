"use client";

import { useEffect, useRef } from "react";
import type { LayerGroup, Map as LeafletMap } from "leaflet";
import "leaflet/dist/leaflet.css";
import { STATUS_NAMES, THEME_COLORS, date, label } from "@/lib/format";
import type { MapPoint, Signal } from "@/lib/types";

function escapeHtml(value: string): string {
  return value.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
}

export type MapFocus = { lat: number; lon: number; zoom: number; key: number } | null;

type Leaflet = typeof import("leaflet");
// Leaflet.markercluster 2 (ESM) : types écrits pour Leaflet 2, d'où un typage minimal ici.
type ClusterGroup = LayerGroup & { clearLayers(): void; addLayers(layers: unknown[]): void };

// Carte Leaflet (tuiles OpenStreetMap), chargée dynamiquement : Leaflet exige `window`.
// Les points proches sont regroupés ; au zoom maximal, un groupe s'ouvre en éventail.
export function ComplaintMap({ points, signals, focus }: { points: MapPoint[]; signals: Signal[]; focus: MapFocus }) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<LeafletMap | null>(null);
  const signalLayer = useRef<LayerGroup | null>(null);
  const clusters = useRef<ClusterGroup | null>(null);
  const leaflet = useRef<Leaflet | null>(null);
  const latest = useRef({ points, signals });

  function draw() {
    const L = leaflet.current;
    if (!L || !signalLayer.current || !clusters.current) return;
    const { points: pts, signals: sigs } = latest.current;
    signalLayer.current.clearLayers();
    for (const signal of sigs) {
      if (signal.lat == null || signal.lon == null) continue;
      L.circle([signal.lat, signal.lon], {
        radius: 2500, color: "#9f1c13", weight: 2, fillColor: "#ef4444", fillOpacity: 0.1, dashArray: "6 4",
      }).bindPopup(`<strong>Signal faible</strong><br>${escapeHtml(label(signal.theme))} à ${escapeHtml(signal.commune)}<br>`
        + `${signal.count} réclamations en 2 jours (habituel ${signal.baseline.toFixed(1)})<br>jour : ${escapeHtml(signal.day)}`)
        .addTo(signalLayer.current);
    }
    const markers = pts.map((point) => {
      // Léger décalage déterministe : les réclamations d'un même quartier partagent ses coordonnées.
      const seed = [...point.id].reduce((s, c) => (s * 31 + c.charCodeAt(0)) % 10007, 7);
      const lat = point.lat + ((seed % 100) - 50) * 0.00004;
      const lon = point.lon + ((Math.floor(seed / 100) % 100) - 50) * 0.00005;
      const recent = !point.id.startsWith("R-");
      return L.circleMarker([lat, lon], {
        radius: recent ? 9 : 6, weight: point.is_duplicate ? 3 : 2, color: point.is_duplicate ? "#17211e" : "#ffffff",
        fillColor: THEME_COLORS[point.theme ?? ""] ?? "#8a948f", fillOpacity: 0.95,
      }).bindPopup(
        `<strong>${escapeHtml(point.id)}</strong><br>${escapeHtml(label(point.theme))}, urgence ${escapeHtml(label(point.urgency))}<br>`
        + `${escapeHtml(point.commune)}${point.quartier ? ", " + escapeHtml(point.quartier) : ""}<br>`
        + `${escapeHtml(date(point.created_at))} · ${escapeHtml(STATUS_NAMES[point.status] ?? point.status)}`
        + `${point.is_duplicate ? "<br>doublon probable" : ""}`
        + (recent ? `<br><a href="/validation?id=${encodeURIComponent(point.id)}">Ouvrir le dossier →</a>` : ""));
    });
    clusters.current.clearLayers();
    clusters.current.addLayers(markers);
  }

  useEffect(() => {
    let disposed = false;
    (async () => {
      const L = await import("leaflet");
      const { MarkerClusterGroup } = await import("leaflet.markercluster");
      if (disposed || !container.current || map.current) return;
      leaflet.current = L;
      map.current = L.map(container.current).setView([32.4, -6.45], 8);
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 18, attribution: "&copy; contributeurs OpenStreetMap",
      }).addTo(map.current);
      signalLayer.current = L.layerGroup().addTo(map.current);
      const group = new (MarkerClusterGroup as unknown as new (options: object) => ClusterGroup)({
        maxClusterRadius: 45, showCoverageOnHover: false, spiderfyOnMaxZoom: true,
        iconCreateFunction: (cluster: { getChildCount(): number }) => {
          const n = cluster.getChildCount();
          const size = n < 10 ? 30 : n < 50 ? 38 : 46;
          return L.divIcon({
            html: `<div class="cluster-badge" style="width:${size}px;height:${size}px">${n}</div>`,
            className: "", iconSize: [size, size],
          });
        },
      });
      clusters.current = group;
      group.addTo(map.current);
      draw();
    })();
    return () => {
      disposed = true;
      map.current?.remove();
      map.current = null;
    };
  }, []);

  useEffect(() => {
    latest.current = { points, signals };
    draw();
  }, [points, signals]);

  useEffect(() => {
    if (focus && map.current) map.current.flyTo([focus.lat, focus.lon], focus.zoom, { duration: 0.8 });
  }, [focus]);

  return <div ref={container} className="h-[min(70vh,680px)] min-h-[420px] w-full overflow-hidden rounded-xl border" role="region" aria-label="Carte des réclamations" />;
}

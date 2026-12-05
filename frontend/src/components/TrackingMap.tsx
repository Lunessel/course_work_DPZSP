"use client";

import "leaflet/dist/leaflet.css";
import { useEffect, useMemo } from "react";
import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip, useMap } from "react-leaflet";
import type { LatLng } from "@/components/MapPicker";
import type { Tracking } from "@/lib/types";

const toTuple = (p: LatLng): [number, number] => [p.lat, p.lng];

/** Keeps the whole route (or the two ends before pick-up) in view. */
function FitBounds({ points }: { points: [number, number][] }) {
  const map = useMap();
  const key = JSON.stringify(points);
  useEffect(() => {
    if (points.length > 1) map.fitBounds(points, { padding: [30, 30] });
    // Only when the set of points changes, not on every courier step.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, key]);
  return null;
}

/** Restaurant, client and the courier on the route. Load it with next/dynamic and ssr: false. */
export default function TrackingMap({ tracking }: { tracking: Tracking }) {
  const route = useMemo(() => tracking.route?.map(toTuple) ?? null, [tracking.route]);
  const ends = [toTuple(tracking.restaurant), ...(tracking.destination ? [toTuple(tracking.destination)] : [])];

  return (
    <MapContainer center={ends[0]} zoom={14} className="h-72 w-full rounded-md border border-neutral-300">
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <FitBounds points={route ?? ends} />
      {route && (
        <Polyline
          positions={route}
          pathOptions={{ color: "#ea580c", weight: 4, opacity: 0.7, dashArray: tracking.approximate ? "8 8" : undefined }}
        />
      )}
      <CircleMarker center={ends[0]} radius={8} pathOptions={{ color: "#404040", fillOpacity: 0.9 }}>
        <Tooltip>Заклад</Tooltip>
      </CircleMarker>
      {tracking.destination && (
        <CircleMarker center={toTuple(tracking.destination)} radius={8} pathOptions={{ color: "#16a34a", fillOpacity: 0.9 }}>
          <Tooltip>Адреса доставки</Tooltip>
        </CircleMarker>
      )}
      {tracking.position && tracking.status === "delivering" && (
        <CircleMarker center={toTuple(tracking.position)} radius={10} pathOptions={{ color: "#ea580c", fillOpacity: 1 }}>
          <Tooltip permanent direction="top">
            Кур’єр
          </Tooltip>
        </CircleMarker>
      )}
    </MapContainer>
  );
}

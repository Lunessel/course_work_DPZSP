"use client";

import "leaflet/dist/leaflet.css";
import { CircleMarker, MapContainer, TileLayer, useMapEvents } from "react-leaflet";

export interface LatLng {
  lat: number;
  lng: number;
}

export const LVIV_CENTER: LatLng = { lat: 49.8397, lng: 24.0297 };

function ClickHandler({ onPick }: { onPick: (point: LatLng) => void }) {
  useMapEvents({ click: (event) => onPick({ lat: event.latlng.lat, lng: event.latlng.lng }) });
  return null;
}

/** Click on the map to choose a point. Load it with next/dynamic and ssr: false. */
export default function MapPicker({ value, onPick }: { value: LatLng | null; onPick: (p: LatLng) => void }) {
  return (
    <MapContainer
      center={value ?? LVIV_CENTER}
      zoom={13}
      className="h-64 w-full rounded-md border border-neutral-300"
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <ClickHandler onPick={onPick} />
      {value && <CircleMarker center={value} radius={9} pathOptions={{ color: "#ea580c", fillOpacity: 0.8 }} />}
    </MapContainer>
  );
}

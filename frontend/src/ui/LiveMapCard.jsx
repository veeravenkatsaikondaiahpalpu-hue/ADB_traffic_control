// src/components/ui/LiveMapCard.jsx
import React, { useEffect, useMemo, useRef, useState } from "react";
import { MapContainer, TileLayer, Marker, Popup, CircleMarker, Polyline, useMapEvents } from "react-leaflet";
import L from "leaflet";
import marker2x from "leaflet/dist/images/marker-icon-2x.png";
import marker1x from "leaflet/dist/images/marker-icon.png";
import shadow from "leaflet/dist/images/marker-shadow.png";

import { fetchRoadSegment, api } from "../api"; // keep whatever you already use
import { fetchGraphSegments } from "../api";
const [snappedMap, setSnappedMap] = useState(new Map());
useEffect(() => {
  let cancelled = false;

  async function runSnap() {
    if (!vehicles?.length) {
      setSnappedMap(new Map());
      return;
    }
    try {
      const res = await fetch("http://localhost:4000/api/graph/snap/batch", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          points: vehicles.map((v) => ({ lat: v.lat, lon: v.lon })),
        }),
      });
      const data = await res.json();
      if (cancelled) return;

      const m = new Map();
      vehicles.forEach((v, idx) => {
        const s = data.snapped?.[idx];
        if (s) m.set(v.id, s);
      });
      setSnappedMap(m);
    } catch {
      // silent: snapping is optional
    }
  }

  runSnap();
  return () => { cancelled = true; };
}, [vehicles]);

function highwayColor(hw) {
  const h = String(hw || "").toLowerCase();
  // You can tweak these. Keeping simple + readable.
  if (h.includes("motorway")) return "#ff6b6b";
  if (h.includes("trunk")) return "#ff922b";
  if (h.includes("primary")) return "#ffd43b";
  if (h.includes("secondary")) return "#74c0fc";
  if (h.includes("tertiary")) return "#63e6be";
  if (h.includes("residential")) return "#ced4da";
  return "#adb5bd";
}

function speedToOpacity(maxspeed) {
  const s = Number(String(maxspeed || "").replace(/[^\d]/g, ""));
  if (!Number.isFinite(s)) return 0.18;
  if (s >= 100) return 0.35;
  if (s >= 70) return 0.28;
  if (s >= 50) return 0.22;
  return 0.18;
}

function zoomToWeight(z) {
  if (z <= 11) return 3;
  if (z <= 13) return 2.5;
  if (z <= 15) return 2;
  return 2;
}

function zoomToLimit(z) {
  if (z <= 11) return 900;
  if (z === 12) return 1600;
  if (z === 13) return 2500;
  if (z === 14) return 4500;
  return 7000;
}



// Fix Leaflet default marker icons
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: marker2x,
  iconUrl: marker1x,
  shadowUrl: shadow,
});

const UPDATE_MS = 3000;

// ---- NEW: bounds watcher (internal, no UI changes) ----
function BoundsWatcher({ onBBox }) {
  useMapEvents({
    moveend: (e) => {
      const b = e.target.getBounds();
      const bbox = {
        minLat: b.getSouth(),
        minLon: b.getWest(),
        maxLat: b.getNorth(),
        maxLon: b.getEast(),
      };
      onBBox(bbox);
    },
    zoomend: (e) => {
      const b = e.target.getBounds();
      const bbox = {
        minLat: b.getSouth(),
        minLon: b.getWest(),
        maxLat: b.getNorth(),
        maxLon: b.getEast(),
      };
      onBBox(bbox);
    },
  });
  return null;
}

export default function LiveMapCard({ center, vehicles = [], selectedId, onSelect }) {
  const selected = useMemo(
    () => vehicles.find((v) => v.id === selectedId) || null,
    [vehicles, selectedId]
  );

  // ---- NEW: road overlay state ----
  const [bbox, setBBox] = useState(null);
  const [roadSegments, setRoadSegments] = useState([]);
  const [roadErr, setRoadErr] = useState("");

  // Debounce fetch so it doesn't spam on map interactions
  const fetchTimer = useRef(null);

  useEffect(() => {
    if (!bbox) return;

    if (fetchTimer.current) clearTimeout(fetchTimer.current);
    fetchTimer.current = setTimeout(async () => {
      try {
        setRoadErr("");
        const data = await fetchGraphSegments(bbox, 2000);
        // data.segments = [{a:[lat,lon], b:[lat,lon], ...}]
        setRoadSegments(Array.isArray(data.segments) ? data.segments : []);
      } catch (e) {
        setRoadErr(e?.message || "Failed to load roads");
        setRoadSegments([]);
      }
    }, 250);

    return () => {
      if (fetchTimer.current) clearTimeout(fetchTimer.current);
    };
  }, [bbox]);

  return (
    <div className="card">
      {/* keep your existing header UI exactly as-is */}

      <MapContainer
        center={center}
        zoom={13}
        style={{ height: 520, width: "100%", borderRadius: 18 }}
      >
        {/* keep your default OSM theme */}
        <TileLayer
          attribution='&copy; OpenStreetMap contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        {/* NEW: invisible watcher */}
        <BoundsWatcher onBBox={setBBox} />

        {/* NEW: road network overlay (behind vehicles) */}
        {roadSegments.map((s, idx) => (
          <Polyline
            key={`${s.road_id || "r"}-${idx}`}
             positions={[s.a, s.b]}
      pathOptions={{
    weight: zoomToWeight(mapZoom),
    opacity: speedToOpacity(s.maxspeed),
    color: highwayColor(s.highway),
  }}
          />
        ))}

        {/* keep your existing vehicle markers exactly as-is */}
        {vehicles.map((v) => (
          <Marker
            key={v.id}
            position={[v.lat, v.lon]}
            eventHandlers={{
              click: () => onSelect?.(v.id),
            }}
          >
            <Popup>
              <div>
                <div><b>{v.name || v.id}</b></div>
                <div>Speed: {v.speed ?? "-"} km/h</div>
              </div>
            </Popup>
          </Marker>
        ))}

        {/* keep your selected highlight if you have it */}
        {selected && (
          <CircleMarker
            center={[selected.lat, selected.lon]}
            radius={10}
            pathOptions={{ opacity: 0.9 }}
          />
        )}
      </MapContainer>

      {/* optional: keep errors silent OR show in console only */}
      {roadErr ? null : null}
    </div>
  );
}

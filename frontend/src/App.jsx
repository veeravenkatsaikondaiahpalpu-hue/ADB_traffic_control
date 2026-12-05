import React, { useEffect, useMemo, useState, useCallback } from "react";
import { socket, isDemoMode } from "./socket";
import { api } from "./api";

// ✅ Keep each import only once
import DataViewer from "./components/DataViewer.jsx";
import VehicleListCard from "./ui/VehicleListCard.jsx";
import DashboardTopBar from "./ui/DashboardTopBar.jsx";

// ✅ These are USED in your JSX, so they must be imported
import LiveMapCard from "./components/LiveMapCard.jsx";
import VehicleDetailsCard from "./components/VehicleDetailsCard.jsx";
import TripHistoryCard from "./components/TripHistory.jsx"; // if your component is TripHistoryCard inside TripHistory.jsx, see note below


// src/api.js
const API_BASE = "http://localhost:4000/api";

export async function fetchGraphSegments(bbox, zoom, limit = 2000) {
  const bboxStr = `${bbox.minLat},${bbox.minLon},${bbox.maxLat},${bbox.maxLon}`;
  const url = `${API_BASE}/graph/segments?bbox=${encodeURIComponent(bboxStr)}&zoom=${zoom}&limit=${limit}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`graph/segments failed (${res.status})`);
  return res.json();
}

export default function App() {
  const [vehicles, setVehicles] = useState([]);
  const [selectedId, setSelectedId] = useState(null);

  // Mode of transport
  const [transportMode, setTransportMode] = useState("car"); // car | bus | tram | sbahn | bike

  // Trips shown in TripHistoryCard
  const [trips, setTrips] = useState([]);

  // Route rendering control
  const [routeMode, setRouteMode] = useState("ALL"); // "ALL" | "SELECTED" | "FROM_TO"
  const [routeQuery, setRouteQuery] = useState({ from: "", to: "" });

  /**
   * Vehicle -> TomTom route_index mapping
   */
  const vehicleRouteMap = useMemo(() => {
    const map = {};
    vehicles.forEach((v, idx) => {
      map[v.id] = idx; // route_index = idx
    });
    return map;
  }, [vehicles]);

  // Socket vehicles updates
  useEffect(() => {
    const onUpdate = (data) => {
      setVehicles(data);

      setSelectedId((prev) => {
        if (prev && data.some((v) => v.id === prev)) return prev;
        return data[0]?.id ?? null;
      });
    };

    socket.on("vehicles:update", onUpdate);
    return () => socket.off("vehicles:update", onUpdate);
  }, []);

  // Selected vehicle object
  const selected = useMemo(
    () => vehicles.find((v) => v.id === selectedId) || null,
    [vehicles, selectedId]
  );

  // Center map
  const center = useMemo(() => {
    const t = selected?.telemetry;
    if (t && Number.isFinite(t.lat) && Number.isFinite(t.lon)) return [t.lat, t.lon];

    if (selected && Number.isFinite(selected.lat) && Number.isFinite(selected.lon)) {
      return [selected.lat, selected.lon];
    }

    return [48.7758, 9.1829]; // Stuttgart fallback
  }, [selected]);

  /**
   * Load trips from backend
   * Endpoint: GET /api/trips?vehicleId=...
   */
  useEffect(() => {
    let mounted = true;

    (async () => {
      try {
        if (!selectedId) {
          setTrips([]);
          return;
        }

        const rows = await api.listTrips(selectedId);
        if (!mounted) return;

        const mapped = (rows || []).slice(0, 50).map((r, i) => ({
          id: r.entity_id || r.trip_id || `TRIP_${i}`,
          vehicleId: r.vehicle_id || selectedId,
          from: r.route_id || "route",
          to: r.stop_id || "stop",
          startedAt: r.timestamp ? new Date(Number(r.timestamp) * 1000).toISOString() : "",
          durationMin: "",
          status: "realtime",
          delay: r.arrival_delay ?? r.departure_delay ?? "",
          tripId: r.trip_id || "",
        }));

        setTrips(mapped);
      } catch (e) {
        console.error("Failed to load trips:", e);
        setTrips([]);
      }
    })();

    return () => {
      mounted = false;
    };
  }, [selectedId]);

  // Auto switch to SELECTED route mode
  const handleSelectVehicle = useCallback((id) => {
    setSelectedId(id);
    setRouteMode("SELECTED");
  }, []);

  const onRouteFinderSubmit = useCallback((from, to) => {
    setRouteQuery({ from, to });
    setRouteMode("FROM_TO");
  }, []);

  const showAllRoutes = useCallback(() => setRouteMode("ALL"), []);
  const showSelectedRoute = useCallback(() => setRouteMode("SELECTED"), []);

  const modeLabel = useMemo(() => {
    const map = {
      car: "Car 🚗",
      bus: "Bus 🚌",
      tram: "Tram 🚋",
      sbahn: "S-Bahn 🚆",
      bike: "Bicycle 🚲",
    };
    return map[transportMode] ?? transportMode;
  }, [transportMode]);

  // The hosted build has no backend; say so plainly rather than letting a
  // visitor assume these vehicles are live traffic.
  const [demo, setDemo] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => setDemo(isDemoMode()), 3000);
    return () => clearTimeout(t);
  }, []);

  return (
    <div className="dash">
      {demo && (
        <div
          style={{
            position: "fixed", left: "50%", transform: "translateX(-50%)",
            bottom: 14, zIndex: 9999, maxWidth: "min(680px, calc(100vw - 28px))",
            background: "rgba(14,18,28,.96)", border: "1px solid rgba(96,165,250,.45)",
            borderRadius: 10, padding: "10px 14px", color: "#dbe4f0",
            fontSize: 12.5, lineHeight: 1.5, boxShadow: "0 10px 30px rgba(0,0,0,.45)",
          }}
        >
          <strong style={{ color: "#93c5fd" }}>Demo mode &mdash; no live backend</strong>
          <br />
          These vehicles follow <strong>real Stuttgart streets</strong> on shortest paths
          precomputed from the project&rsquo;s OpenStreetMap graph (87,157 nodes, 157,972 edges).
          The full system computes these live in Neo4j with Redis vehicle state; a static host
          cannot run those services.{" "}
          <a
            href="https://github.com/veeravenkatsaikondaiahpalpu-hue/ADB_traffic_control"
            target="_blank" rel="noopener noreferrer"
            style={{ color: "#93c5fd" }}
          >
            Source and architecture
          </a>
        </div>
      )}
      <div className="dash__container">
        <DashboardTopBar
          greeting="Good Afternoon"
          location="Stuttgart"
          temperature="9°C"
          selectedMode={modeLabel}
        />

        <div className="dash__grid">
          <VehicleListCard
            vehicles={vehicles}
            selectedId={selectedId}
            onSelect={handleSelectVehicle}
            onManualTick={() => socket.emit("vehicles:tick")}
            transportMode={transportMode}
          />

          <LiveMapCard
            center={center}
            vehicles={vehicles}
            selectedId={selectedId}
            onSelect={handleSelectVehicle}
            transportMode={transportMode}
            setTransportMode={setTransportMode}
            routeMode={routeMode}
            routeQuery={routeQuery}
            vehicleRouteMap={vehicleRouteMap}
            onShowAllRoutes={showAllRoutes}
            onShowSelectedRoute={showSelectedRoute}
            onRouteFinderSubmit={onRouteFinderSubmit}
          />

          <div className="dash__rightCol">
            <VehicleDetailsCard vehicle={selected} transportMode={transportMode} />
            <TripHistoryCard trips={trips} transportMode={transportMode} />

            
          </div>
        </div>

        <div className="dash__footer muted">
          Selected mode: <b>{modeLabel}</b> • Routes: <b>{routeMode}</b> • Vehicles update via
          Socket.IO • Click marker/vehicle to switch to Selected Route
        </div>
      </div>
    </div>
  );
}

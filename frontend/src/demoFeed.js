/**
 * Offline demo feed.
 *
 * The hosted demo is a static build: there is no FastAPI backend, no Neo4j and
 * no Redis, because a static host cannot run them. This module stands in for
 * the backend by replaying routes that were precomputed from the same
 * OpenStreetMap graph the live system loads into Neo4j
 * (backend/data/make_demo_routes.py).
 *
 * It emits exactly the payload shape main.py broadcasts on "vehicles:update",
 * so no component needs to know which source it is reading.
 *
 * It activates only when the real backend does not answer, so `npm run dev`
 * against a running backend behaves exactly as before.
 */

const TICK_MS = 1000;
const ROUTES_URL = `${import.meta.env.BASE_URL || "/"}data/demo_routes.json`;

let routesPromise = null;

function loadRoutes() {
  if (!routesPromise) {
    routesPromise = fetch(ROUTES_URL)
      .then((r) => {
        if (!r.ok) throw new Error(`demo_routes.json: HTTP ${r.status}`);
        return r.json();
      })
      .catch((err) => {
        console.error("[demo] could not load precomputed routes", err);
        return { vehicles: [] };
      });
  }
  return routesPromise;
}

/**
 * A minimal stand-in for a socket.io client: on / off / emit, and the same
 * event name. Vehicles advance one graph node per tick and reverse at the end
 * of their route, so the map keeps moving indefinitely.
 */
export function createDemoSocket() {
  const handlers = new Map();
  let state = [];
  let timer = null;
  let started = false;

  const emitUpdate = () => {
    const now = Date.now();
    const payload = state.map((v) => {
      const node = v.path[v.index];
      const moving = v.path.length > 1;
      return {
        id: v.id,
        mode: "car",
        lat: node.lat,
        lon: node.lon,
        speed: v.speed,
        telemetry: {
          lat: node.lat,
          lon: node.lon,
          speed: v.speed,
          speedKmh: v.speed,
          status: moving ? "moving" : "stopped",
          updatedAt: now,
        },
      };
    });
    (handlers.get("vehicles:update") || []).forEach((fn) => fn(payload));
  };

  const step = () => {
    state.forEach((v) => {
      v.index += v.dir;
      if (v.index >= v.path.length - 1) {
        v.index = v.path.length - 1;
        v.dir = -1;
      } else if (v.index <= 0) {
        v.index = 0;
        v.dir = 1;
      }
    });
    emitUpdate();
  };

  async function start() {
    if (started) return;
    started = true;
    const data = await loadRoutes();
    state = (data.vehicles || []).map((v, i) => ({
      id: v.id,
      path: v.path,
      speed: v.speed_kmh || 40,
      // stagger starts so vehicles are spread along their routes
      index: Math.floor((i / Math.max(data.vehicles.length, 1)) * v.path.length),
      dir: 1,
    }));
    emitUpdate();
    timer = setInterval(step, TICK_MS);
  }

  return {
    isDemo: true,
    on(event, fn) {
      if (!handlers.has(event)) handlers.set(event, []);
      handlers.get(event).push(fn);
      if (event === "vehicles:update") start();
      return this;
    },
    off(event, fn) {
      const list = handlers.get(event);
      if (list) handlers.set(event, list.filter((f) => f !== fn));
      return this;
    },
    emit(event) {
      if (event === "vehicles:tick") step();
      return this;
    },
    stop() {
      if (timer) clearInterval(timer);
      timer = null;
    },
  };
}

/** Trip rows for the selected vehicle, derived from its precomputed route. */
export async function demoTrips(vehicleId) {
  const data = await loadRoutes();
  const v = (data.vehicles || []).find((x) => x.id === vehicleId);
  if (!v) return [];
  const km = (v.length_m || 0) / 1000;
  const minutes = Math.max(1, Math.round((km / Math.max(v.speed_kmh, 1)) * 60));
  const now = Math.floor(Date.now() / 1000);
  return [0, 1, 2].map((i) => ({
    entity_id: `${vehicleId}_leg_${i + 1}`,
    trip_id: `${vehicleId}-${i + 1}`,
    vehicle_id: vehicleId,
    route_id: `OSM route ${km.toFixed(1)} km`,
    stop_id: `${v.path.length} nodes`,
    timestamp: now - i * minutes * 60,
    arrival_delay: 0,
  }));
}

export async function demoVehicles() {
  const data = await loadRoutes();
  return (data.vehicles || []).map((v) => ({
    vehicle_id: v.id,
    lat: v.path[0].lat,
    lon: v.path[0].lon,
    speed: v.speed_kmh,
  }));
}

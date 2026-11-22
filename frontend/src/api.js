// src/api.js
/**
 * ✅ One source of truth:
 * Backend is running at 4000 (from server.js)
 */
export const API_BASE = "http://localhost:4000/api";

/**
 * Generic JSON helper
 */
export async function fetchJSON(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });

  if (res.status === 204) return null;

  const contentType = res.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    const text = await res.text();
    throw new Error(
      `Expected JSON but got "${contentType}".\nURL: ${API_BASE}${path}\nResponse (first 200): ${text.slice(
        0,
        200
      )}`
    );
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data?.error || `Request failed (${res.status})`);
  return data;
}

// ------------------------------
// Existing graph endpoints
// ------------------------------
export async function fetchGraphSegments(bbox, zoom = 13, limit = 2000) {
  const bboxStr = `${bbox.minLat},${bbox.minLon},${bbox.maxLat},${bbox.maxLon}`;
  return fetchJSON(`/graph/segments?bbox=${encodeURIComponent(bboxStr)}&zoom=${zoom}&limit=${limit}`);
}

// ------------------------------
// ✅ MongoDB endpoints (NEW)
// ------------------------------
export async function fetchMongoVehicles() {
  return fetchJSON(`/mongo/vehicles`);
}

export async function fetchMongoLatestVehiclePositions() {
  return fetchJSON(`/mongo/vehicle-positions/latest`);
}

// keep your existing api object if UI expects it
export const api = {
  health: () => fetchJSON("/health"),

  // If UI calls these, you can point them to Mongo now:
  listVehicles: () => fetchMongoVehicles(),

  // App.jsx calls this for the selected vehicle (backend: GET /api/trips)
  listTrips: (vehicleId) => fetchJSON(`/trips?vehicleId=${encodeURIComponent(vehicleId)}`),
};

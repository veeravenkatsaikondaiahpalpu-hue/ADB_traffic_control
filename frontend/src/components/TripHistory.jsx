import React, { useMemo } from "react";

export default function TripHistoryCard({ trips = [], transportMode = "car" }) {
  const shown = useMemo(() => (trips || []).slice(0, 20), [trips]);

  return (
    <div className="card" style={{ borderRadius: 16, padding: 12 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
        <div style={{ fontWeight: 800 }}>Trip History</div>
        <div style={{ opacity: 0.75, fontSize: 12 }}>
          Mode: <b>{transportMode}</b> • Trips: <b>{trips?.length ?? 0}</b>
        </div>
      </div>

      <div style={{ marginTop: 10 }}>
        {shown.length === 0 ? (
          <div style={{ opacity: 0.75 }}>No trips yet (waiting for backend /api/trips).</div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {shown.map((t) => (
              <div
                key={t.id}
                style={{
                  border: "1px solid #2a2a2a",
                  borderRadius: 14,
                  padding: 10,
                  display: "grid",
                  gap: 6,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", gap: 10 }}>
                  <div style={{ fontWeight: 700 }}>
                    {t.from || "route"} → {t.to || "stop"}
                  </div>
                  <div style={{ opacity: 0.8, fontSize: 12 }}>{t.status || "realtime"}</div>
                </div>

                <div style={{ display: "flex", flexWrap: "wrap", gap: 10, opacity: 0.85, fontSize: 12 }}>
                  <span>
                    <b>Vehicle:</b> {t.vehicleId || "—"}
                  </span>
                  <span>
                    <b>TripId:</b> {t.tripId || "—"}
                  </span>
                  <span>
                    <b>Delay:</b> {t.delay === "" || t.delay === undefined ? "—" : `${t.delay}s`}
                  </span>
                </div>

                {t.startedAt && (
                  <div style={{ opacity: 0.75, fontSize: 12 }}>
                    <b>Start:</b> {t.startedAt}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {trips?.length > 20 && (
        <div style={{ marginTop: 10, opacity: 0.7, fontSize: 12 }}>
          Showing 20 of {trips.length} trips
        </div>
      )}
    </div>
  );
}

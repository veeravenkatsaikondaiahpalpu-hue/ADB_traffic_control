"""
Precompute vehicle routes from the real Stuttgart road graph.

Why this exists
---------------
The hosted demo has no Neo4j, no Redis and no backend: a static host cannot run
them. Rather than invent coordinates, this script walks the same graph the live
system uses — the OpenStreetMap-derived nodes.csv and roads.csv — and runs the
same kind of shortest-path query Neo4j serves at runtime. The result is baked
into one JSON file the frontend replays.

So the demo shows vehicles following genuine Stuttgart streets on genuine
shortest paths. What it does not do is compute them live.

Usage
-----
    python make_demo_routes.py                 # 12 routes -> ../../frontend/public/data/demo_routes.json
    python make_demo_routes.py --vehicles 20
"""

from __future__ import annotations

import argparse
import csv
import heapq
import json
import math
import random
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
NODES = HERE / "nodes.csv"
ROADS = HERE / "roads.csv"
OUT = HERE.parents[1] / "frontend" / "public" / "data" / "demo_routes.json"

# Roughly central Stuttgart, so routes stay in a recognisable area.
CENTRE = (48.7758, 9.1829)
RADIUS_KM = 4.0


def haversine_km(a_lat: float, a_lon: float, b_lat: float, b_lon: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    dp = math.radians(b_lat - a_lat)
    dl = math.radians(b_lon - a_lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def load_graph():
    coords: dict[str, tuple[float, float]] = {}
    with open(NODES, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            try:
                coords[row["node_id"]] = (float(row["latitude"]), float(row["longitude"]))
            except (TypeError, ValueError):
                continue

    adj: dict[str, list[tuple[str, float, float]]] = defaultdict(list)
    edges = 0
    with open(ROADS, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            a, b = row["from_node"], row["to_node"]
            if a not in coords or b not in coords:
                continue
            try:
                dist = float(row["distance_m"])
            except (TypeError, ValueError):
                continue
            try:
                speed = float(row["maxspeed"])
            except (TypeError, ValueError):
                speed = 50.0
            speed = speed if 5 <= speed <= 130 else 50.0

            adj[a].append((b, dist, speed))
            edges += 1
            # roads.csv marks direction; the loader adds a reverse edge for
            # two-way streets, so the demo graph matches what Neo4j holds.
            if str(row.get("oneway", "")).strip().lower() not in ("yes", "true", "1"):
                adj[b].append((a, dist, speed))
                edges += 1

    return coords, adj, edges


def dijkstra(adj, start: str, goal: str, cap: int = 200_000):
    dist = {start: 0.0}
    prev: dict[str, str] = {}
    pq = [(0.0, start)]
    seen = set()
    visited = 0

    while pq:
        d, u = heapq.heappop(pq)
        if u in seen:
            continue
        seen.add(u)
        visited += 1
        if u == goal:
            break
        if visited > cap:
            return None
        for v, w, _ in adj.get(u, ()):
            nd = d + w
            if nd < dist.get(v, float("inf")):
                dist[v] = nd
                prev[v] = u
                heapq.heappush(pq, (nd, v))

    if goal not in dist:
        return None
    path = [goal]
    while path[-1] != start:
        path.append(prev[path[-1]])
    path.reverse()
    return path, dist[goal]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vehicles", type=int, default=12)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--min-km", type=float, default=1.5)
    args = ap.parse_args()

    print("Loading graph ...")
    coords, adj, edges = load_graph()
    print(f"  {len(coords):,} nodes, {edges:,} directed edges")

    central = [
        n for n, (la, lo) in coords.items()
        if haversine_km(la, lo, *CENTRE) <= RADIUS_KM and adj.get(n)
    ]
    print(f"  {len(central):,} connected nodes within {RADIUS_KM} km of centre")

    rng = random.Random(args.seed)
    routes = []
    attempts = 0

    while len(routes) < args.vehicles and attempts < args.vehicles * 40:
        attempts += 1
        a, b = rng.choice(central), rng.choice(central)
        if a == b:
            continue
        if haversine_km(*coords[a], *coords[b]) < args.min_km:
            continue
        found = dijkstra(adj, a, b)
        if not found:
            continue
        path, metres = found
        if len(path) < 25:
            continue

        speeds = []
        for i in range(len(path) - 1):
            for v, _w, sp in adj.get(path[i], ()):
                if v == path[i + 1]:
                    speeds.append(sp)
                    break
        avg_speed = round(sum(speeds) / len(speeds)) if speeds else 50

        routes.append({
            "id": f"veh_{len(routes) + 1:02d}",
            "speed_kmh": int(avg_speed),
            "length_m": round(metres),
            "path": [{"lat": round(coords[n][0], 6), "lon": round(coords[n][1], 6)} for n in path],
        })
        print(f"  route {len(routes):2d}: {len(path):4d} nodes, {metres/1000:5.2f} km, ~{avg_speed} km/h")

    payload = {
        "generated_from": "OpenStreetMap Stuttgart extract (nodes.csv / roads.csv)",
        "method": "Dijkstra shortest path by distance_m over the same graph loaded into Neo4j",
        "note": "Precomputed for the static demo. The live system computes these in Neo4j at runtime.",
        "graph": {"nodes": len(coords), "directed_edges": edges},
        "vehicles": routes,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    size_kb = OUT.stat().st_size / 1024
    print(f"\nWrote {len(routes)} routes to {OUT}  ({size_kb:.0f} KB)")


if __name__ == "__main__":
    main()

import asyncio
import json
import time
import redis
import socketio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from neo4j import GraphDatabase

import os

from dotenv import load_dotenv

load_dotenv()

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")
if not NEO4J_PASSWORD:
    raise SystemExit(
        "NEO4J_PASSWORD is not set. Copy backend/.env.example to backend/.env "
        "and set it, or export NEO4J_PASSWORD before running."
    )

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))


# =========================
# CONFIG
# =========================



UPDATE_INTERVAL = 1  # seconds
SPAWN_INTERVAL = 2   # seconds between vehicle spawns
PATH_OFFSET_STEP = 5 # spacing between vehicles on same path

# =========================
# CONNECTIONS
# =========================

# Redis
r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

# Neo4j
driver = GraphDatabase.driver(
    NEO4J_URI,
    auth=(NEO4J_USER, NEO4J_PASSWORD)
)

# Socket.IO
sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins="*"
)

# FastAPI
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Wrap FastAPI with Socket.IO and run THIS app (python main.py, port 4000).
# app.mount("/", ASGIApp(sio, other_asgi_app=app)) mounted app inside itself -> infinite recursion on REST calls.
socket_app = socketio.ASGIApp(sio, other_asgi_app=app)

# =========================
# SOCKET EVENTS
# =========================

@sio.event
async def connect(sid, environ):
    print("Client connected:", sid)

@sio.event
async def disconnect(sid):
    print("Client disconnected:", sid)

# =========================
# NEO4J HELPERS
# =========================

def snap_to_road(lat, lon):
    query = """
    MATCH (n:Intersection)
    WITH n,
         point({latitude: n.lat, longitude: n.lon}) AS roadPoint,
         point({latitude: $lat, longitude: $lon}) AS vehiclePoint
    RETURN n.node_id AS nodeId, n.lat AS lat, n.lon AS lon
    ORDER BY point.distance(roadPoint, vehiclePoint)
    LIMIT 1
    """
    with driver.session() as session:
        record = session.run(query, lat=lat, lon=lon).single()
        return record["nodeId"], record["lat"], record["lon"]

def compute_path(start_node, end_node):
    query = """
    MATCH (start:Intersection {node_id: $start}),
          (end:Intersection {node_id: $end})
    MATCH p = shortestPath((start)-[:ROAD_TO*]->(end))
    UNWIND nodes(p) AS n
    RETURN n.node_id AS nodeId, n.lat AS lat, n.lon AS lon
    """
    with driver.session() as session:
        result = session.run(query, start=start_node, end=end_node)
        return [
            {"id": r["nodeId"], "lat": r["lat"], "lon": r["lon"]}
            for r in result
        ]

# =========================
# VEHICLE CREATION
# =========================

def create_vehicle(
    vehicle_id,
    start_lat,
    start_lon,
    end_lat,
    end_lon,
    speed_kmh,
    start_index,
    route_from="",
    route_to=""
):
    start_node, _, _ = snap_to_road(start_lat, start_lon)
    end_node, _, _ = snap_to_road(end_lat, end_lon)

    path = compute_path(start_node, end_node)

    if not path:
        print(f"No path found for vehicle {vehicle_id}")
        return

    start_index = min(start_index, len(path) - 1)

    r.hset(
        f"vehicle:{vehicle_id}",
        mapping={
            "vehicle_id": vehicle_id,
            "path": json.dumps(path),
            "path_index": start_index,
            "speed_kmh": speed_kmh,
            # same fields traffic_simulator.py / redis_ingestor.py write, so every vehicle:* hash has them
            "latitude": path[start_index]["lat"],
            "longitude": path[start_index]["lon"],
            "route_from": route_from,
            "route_to": route_to,
            "started_at": int(time.time())
        }
    )

    print(f"Spawned {vehicle_id} at path index {start_index}")

# =========================
# VEHICLE SPAWNER (ANTI-CLUSTERING)
# =========================

async def spawn_vehicles():
    routes = [
        # Stuttgart (the graph in Neo4j is Stuttgart; points from traffic_simulator.py corridors)
        ("Hauptbahnhof", "Charlottenplatz", 48.7830, 9.1815, 48.7755, 9.1860),
        ("Bad Cannstatt", "Charlottenplatz", 48.7905, 9.2070, 48.7780, 9.1860),
        ("Feuerbach", "Hauptbahnhof", 48.8090, 9.1570, 48.7805, 9.1798),
    ]

    vehicle_count = 0

    while True:
        route = routes[vehicle_count % len(routes)]

        create_vehicle(
            vehicle_id=f"V{vehicle_count}",
            start_lat=route[2],
            start_lon=route[3],
            end_lat=route[4],
            end_lon=route[5],
            speed_kmh=40,
            start_index=vehicle_count * PATH_OFFSET_STEP,
            route_from=route[0],
            route_to=route[1]
        )

        vehicle_count += 1
        await asyncio.sleep(SPAWN_INTERVAL)

# =========================
# VEHICLE BROADCASTER
# =========================

async def vehicle_broadcaster():
    while True:
        vehicles = []

        # an error here used to kill this task silently -> updates stopped for good
        try:
            for key in r.scan_iter("vehicle:*"):
                data = r.hgetall(key)

                # key expired between scan and read
                if "latitude" not in data:
                    continue

                speed = int(float(data["speed_kmh"]))
                moving = speed > 0

                if "path" in data:
                    path = json.loads(data["path"])
                    idx = int(data["path_index"])

                    moving = idx < len(path) - 1
                    if moving:
                        idx += 1

                    node = path[idx]
                    lat, lon = node["lat"], node["lon"]
                    r.hset(key, mapping={"path_index": idx, "latitude": lat, "longitude": lon})
                else:
                    # vehicle written by traffic_simulator.py / redis_ingestor.py
                    lat, lon = float(data["latitude"]), float(data["longitude"])

                vehicles.append({
                    "id": data["vehicle_id"],
                    "mode": "car",
                    "lat": lat,
                    "lon": lon,
                    "speed": speed,
                    "telemetry": {
                        "lat": lat,
                        "lon": lon,
                        "speed": speed,
                        # VehicleDetailsCard reads these three
                        "speedKmh": speed,
                        "status": "moving" if moving else "stopped",
                        "updatedAt": int(time.time() * 1000)
                    }
                })

            await sio.emit("vehicles:update", vehicles)
        except Exception as e:
            print("Broadcast error:", e)

        await asyncio.sleep(UPDATE_INTERVAL)

# =========================
# REST API (frontend calls these on /api)
# =========================

@app.get("/api/health")
def health():
    try:
        redis_ok = r.ping()
    except redis.exceptions.ConnectionError:
        redis_ok = False

    try:
        driver.verify_connectivity()
        neo4j_ok = True
    except Exception:
        neo4j_ok = False

    return {"status": "ok" if redis_ok and neo4j_ok else "degraded", "redis": redis_ok, "neo4j": neo4j_ok}

@app.get("/api/trips")
def trips(vehicleId: str):
    data = r.hgetall(f"vehicle:{vehicleId}")

    if "started_at" not in data:
        return []

    # App.jsx shows route_id as "from" and stop_id as "to"
    return [{
        "trip_id": f"{vehicleId}_trip",
        "vehicle_id": vehicleId,
        "route_id": data["route_from"],
        "stop_id": data["route_to"],
        "timestamp": int(data["started_at"])
    }]

# =========================
# STARTUP
# =========================

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(vehicle_broadcaster())
    asyncio.create_task(spawn_vehicles())

# Run: python main.py   (frontend socket.js / api.js connect to port 4000)
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(socket_app, host="0.0.0.0", port=4000)

import asyncio
import redis
import socketio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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


# Redis connection
r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

# Socket.IO server
sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins="*"
)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Wrap FastAPI with Socket.IO (mounting app inside itself recursed)
# run with: uvicorn realtime_server:socket_app --port 4000
socket_app = socketio.ASGIApp(sio, other_asgi_app=app)


@sio.event
async def connect(sid, environ):
    print("Client connected:", sid)


@sio.event
async def disconnect(sid):
    print("Client disconnected:", sid)


async def vehicle_broadcaster():
    while True:
        vehicles = []

        for key in r.scan_iter("vehicle:*"):
            data = r.hgetall(key)

            # key expired between scan and read
            if "latitude" not in data:
                continue

            vehicles.append({
                "id": data["vehicle_id"],  # frontend expects `id`
                  "mode": "car", 
                "lat": float(data["latitude"]),
                "lon": float(data["longitude"]),
                "speed": int(data["speed_kmh"]),
                "telemetry": {
                    "lat": float(data["latitude"]),
                    "lon": float(data["longitude"]),
                    "speed": int(data["speed_kmh"])
                }
            })

        await sio.emit("vehicles:update", vehicles)
        await asyncio.sleep(1)  # update every second


@app.on_event("startup")
async def startup_event():
    asyncio.create_task(vehicle_broadcaster())

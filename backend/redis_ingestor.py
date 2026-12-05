import redis
import json
import sys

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


r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
TTL_SECONDS = 25

for line in sys.stdin:
    event = json.loads(line)

    key = f"vehicle:{event['vehicle_id']}"

    r.hset(key, mapping={
        "vehicle_id": event["vehicle_id"],
        "road_segment_id": event["road_segment_id"],
        "latitude": event["latitude"],
        "longitude": event["longitude"],
        "speed_kmh": event["speed_kmh"],
        "signal_source": event["signal_source"],
        "timestamp": event["timestamp"]
    })

    r.expire(key, TTL_SECONDS)

import redis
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


# Redis
redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

# Neo4j

driver = GraphDatabase.driver(
    NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD)
)

def get_vehicle_speed(vehicle_id):
    key = f"vehicle:{vehicle_id}"
    speed = redis_client.hget(key, "speed_kmh")
    return float(speed) if speed else None

def compute_eta(start_node, end_node, vehicle_id):
    live_speed = get_vehicle_speed(vehicle_id)

    if live_speed is None:
        raise Exception("Vehicle not live")

    query = """
    MATCH (start:Intersection {node_id: $start}),
          (end:Intersection {node_id: $end})
    MATCH p = (start)-[:ROAD_TO*1..50]->(end)
    WITH p,
         reduce(
           time = 0.0,
           r IN relationships(p) |
           time + (r.distance_m /
                   (min($speed, r.maxspeed) * 1000.0 / 3600.0))
         ) AS total_time
    RETURN total_time
    ORDER BY total_time
    LIMIT 1
    """

    with driver.session() as session:
        result = session.run(
            query,
            start=start_node,
            end=end_node,
            speed=live_speed
        )
        record = result.single()
        return record["total_time"]

# Example usage
eta = compute_eta(
    start_node="434201",
    end_node="1478323292",
    vehicle_id="V_012"
)

print(f"ETA (seconds): {eta:.2f}")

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


driver = GraphDatabase.driver(
    NEO4J_URI,
    auth=(NEO4J_USER, NEO4J_PASSWORD)
)

def load_roads():
    roads = {}

    query = """
    MATCH (a:Intersection)-[r:ROAD_TO]->(b:Intersection)
    RETURN r.road_id AS road_id,
           a.node_id AS from_node,
           b.node_id AS to_node,
           a.lat AS lat1, a.lon AS lon1,
           b.lat AS lat2, b.lon AS lon2,
           r.distance_m AS distance
    """

    with driver.session() as s:
        for row in s.run(query):
            roads[row["road_id"]] = {
                "from": row["from_node"],
                "to": row["to_node"],
                "lat1": row["lat1"],
                "lon1": row["lon1"],
                "lat2": row["lat2"],
                "lon2": row["lon2"],
                "distance": row["distance"]
            }

    return roads

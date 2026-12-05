import csv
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


# Loads nodes.csv + roads.csv (from data_cleaning.py) into Neo4j.
# Run from the data folder:  python load_to_neo4j.py
#
# Schema (same as eta_service.py / road_graph.py use):
#   (:Intersection {node_id, lat, lon})-[:ROAD_TO {road_id, highway, lanes, maxspeed, oneway, distance_m}]->(:Intersection)

# =========================
# CONFIG
# =========================


NODE_CSV = "nodes.csv"
ROAD_CSV = "roads.csv"
BATCH_SIZE = 5000

driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

# =========================
# HELPERS
# =========================

def to_speed(value):
    # maxspeed has two text values: "signals" (variable signs) and "none" (no limit, Autobahn)
    if value.isdigit():
        return int(value)
    if value == "none":
        return 130
    return 50

def directions(row):
    # roads.csv has each segment once, in the order OSM drew the way.
    # Two-way streets need an edge both ways, otherwise -[:ROAD_TO*]-> can only drive one direction.
    a, b = row["from_node"], row["to_node"]
    if row["oneway"] in ("yes", "true", "1"):
        return [(a, b)]
    if row["oneway"] == "-1":
        return [(b, a)]
    return [(a, b), (b, a)]

def read_nodes():
    with open(NODE_CSV, encoding="utf-8") as f:
        return [
            {"node_id": r["node_id"], "lat": float(r["latitude"]), "lon": float(r["longitude"])}
            for r in csv.DictReader(f)
        ]

def read_roads():
    edges = []
    with open(ROAD_CSV, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            for a, b in directions(r):
                edges.append({
                    "from_node": a,
                    "to_node": b,
                    "road_id": r["road_id"],
                    "highway": r["highway"],
                    "lanes": int(r["lanes"]),
                    "maxspeed": to_speed(r["maxspeed"]),
                    "oneway": r["oneway"],
                    "distance_m": float(r["distance_m"])
                })
    return edges

def run_in_batches(session, query, rows, name):
    for i in range(0, len(rows), BATCH_SIZE):
        session.run(query, rows=rows[i:i + BATCH_SIZE]).consume()
        print(f"{name}: {min(i + BATCH_SIZE, len(rows))}/{len(rows)}")

# =========================
# QUERIES
# =========================

# Unique node_id also creates an index -> MATCH/MERGE by id is fast (otherwise every lookup scans all nodes)
CREATE_CONSTRAINT = """
CREATE CONSTRAINT intersection_node_id IF NOT EXISTS
FOR (n:Intersection) REQUIRE n.node_id IS UNIQUE
"""

LOAD_NODES = """
UNWIND $rows AS row
MERGE (n:Intersection {node_id: row.node_id})
SET n.lat = row.lat, n.lon = row.lon
"""

LOAD_ROADS = """
UNWIND $rows AS row
MATCH (a:Intersection {node_id: row.from_node})
MATCH (b:Intersection {node_id: row.to_node})
MERGE (a)-[r:ROAD_TO]->(b)
SET r.road_id = row.road_id,
    r.highway = row.highway,
    r.lanes = row.lanes,
    r.maxspeed = row.maxspeed,
    r.oneway = row.oneway,
    r.distance_m = row.distance_m
"""

# =========================
# MAIN
# =========================

if __name__ == "__main__":
    nodes = read_nodes()
    roads = read_roads()
    print(f"Read {len(nodes)} nodes and {len(roads)} directed road edges")

    with driver.session() as session:
        session.run(CREATE_CONSTRAINT).consume()
        run_in_batches(session, LOAD_NODES, nodes, "nodes")
        run_in_batches(session, LOAD_ROADS, roads, "roads")

        count = session.run("MATCH ()-[r:ROAD_TO]->() RETURN count(r) AS c").single()["c"]
        print(f"Done. ROAD_TO relationships in Neo4j: {count}")

    driver.close()

# ADB Traffic Control

Real-time traffic dashboard for **Stuttgart**. Vehicles drive on a road graph built from OpenStreetMap data. The graph is stored in **Neo4j**, live vehicle state is kept in **Redis**, and positions reach a React map in real time over **Socket.IO**. **MongoDB** stores vehicle records.

## Team

| Member | Responsibilities |
|---|---|
| [veeravenkatsaikondaiahpalpu-hue](https://github.com/veeravenkatsaikondaiahpalpu-hue) (team lead) | Project planning and system architecture; data acquisition and cleaning (OSM); Neo4j road graph; Redis live vehicle state; Python backend (FastAPI + Socket.IO) |
| [AbhilashAnuku](https://github.com/AbhilashAnuku) | MongoDB (vehicle records and latest positions, Express + Mongoose) |
| [saquib20](https://github.com/saquib20) | Frontend: React + Leaflet dashboard |

## Architecture

```
OpenStreetMap (Overpass export)
        |  data_cleaning.py
        v
nodes.csv / roads.csv --load_to_neo4j.py--> Neo4j  (:Intersection)-[:ROAD_TO]->(:Intersection)
                                               |  snap to road, shortest path, ETA
                                               v
traffic_simulator.py / redis_ingestor.py --> Redis  vehicle:{id} hashes (position, speed, route)
                                               |
                                               v
                               main.py  FastAPI + Socket.IO  (port 4000)
                                               |  "vehicles:update" every second
                                               v
                                   React + Leaflet dashboard  <-- MongoDB API (vehicles)
```

| Layer | Technology | Used for |
|---|---|---|
| Graph database | Neo4j 5 | Road network: nearest-node snapping, shortest paths, ETA |
| In-memory store | Redis 7 | Live vehicle positions and speeds, with expiry for stale vehicles |
| Document database | MongoDB | Vehicle records and latest positions |
| Backend | Python, FastAPI, python-socketio | Spawns vehicles on Neo4j routes and broadcasts them from Redis |
| Frontend | React 19, Vite, Leaflet | Live map, vehicle list, details card and trip history |

## Data

- **Source:** OpenStreetMap, exported with the Overpass API (snapshot 2026-02-03).
- **Area:** Stuttgart, 48.70–48.86 N and 9.09–9.33 E.
- **Road types:** motorway through residential, including their link roads.
- **Size:** 18,008 roads, split into 87,157 nodes and 91,129 segments.
- **Cleaning** (`backend/data/data_cleaning.py`):
  - parses the XML and keeps only `highway` ways;
  - splits each way into node-to-node segments;
  - computes segment length with the haversine formula;
  - fills defaults for missing `lanes`, `maxspeed` and `oneway`.
- **Loading** (`backend/data/load_to_neo4j.py`):
  - adds a uniqueness constraint on `node_id`;
  - adds a reverse edge for every two-way street;
  - converts text speed limits (`signals`, `none`) to numbers.

## Run locally

```powershell
cd backend
copy .env.example .env               # then set NEO4J_PASSWORD in .env
docker compose up -d                 # Neo4j (7474 / 7687) + Redis (6379)
pip install -r requirements.txt
cd data; python load_to_neo4j.py; cd ..
python main.py                       # API + Socket.IO on http://localhost:4000
```

Configuration comes from `backend/.env`; nothing reads a hardcoded password. The services fail
with a clear message if `NEO4J_PASSWORD` is unset, and `.env` is gitignored.

```powershell
cd frontend
npm install
npm run dev
```

Optional: run `python traffic_simulator.py` to drive extra vehicles along Stuttgart corridors through Redis.

## Repository layout

```
backend/
  main.py               FastAPI + Socket.IO server: vehicles follow Neo4j routes, state in Redis
  realtime_server.py    first server: broadcasts Redis vehicles over Socket.IO
  all_in_code.py        Neo4j routing + Redis + Socket.IO in one file (single test vehicle)
  traffic_simulator.py  corridor-based traffic writing to Redis
  redis_ingestor.py     JSON-lines vehicle events -> Redis
  eta_service.py        ETA from Neo4j road graph + live speed in Redis
  road_graph.py         reads road segments from Neo4j
  neo4j_test.py         Neo4j connection check
  package.json          Express + Mongoose dependencies for the MongoDB service
  data/                 OSM export, cleaning script, cleaned CSVs, Neo4j loader
frontend/               React + Vite + Leaflet dashboard
```

## API

| Endpoint | Description |
|---|---|
| Socket.IO `vehicles:update` | All live vehicles, sent every second |
| `GET /api/health` | Redis and Neo4j connection status |
| `GET /api/trips?vehicleId=` | Current trip of a vehicle |

## Roadmap

- Weighted shortest path (distance or travel time) instead of hop count.
- Point index in Neo4j for nearest-road snapping.
- Limit the number of spawned vehicles and expire them in Redis.
- Async Redis and Neo4j drivers in the FastAPI server.
- Add `unclassified` and `living_street` roads to the OSM export, and treat roundabouts as one-way.

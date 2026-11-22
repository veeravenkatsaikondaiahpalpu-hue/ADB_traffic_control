# ADB Traffic Control

Real-time traffic dashboard for **Stuttgart**. Vehicles drive on a road graph built from OpenStreetMap data. Live vehicle state is kept in Redis and positions reach a map in the browser in real time.

## Team

| Member | Responsibilities |
|---|---|
| [veeravenkatsaikondaiahpalpu-hue](https://github.com/veeravenkatsaikondaiahpalpu-hue) (team lead) | Project planning and system architecture; data acquisition and cleaning (OSM); Neo4j road graph; Redis live vehicle state; Python backend (FastAPI + Socket.IO) |
| [AbhilashAnuku](https://github.com/AbhilashAnuku) | MongoDB (vehicle records and latest positions, Express + Mongoose) |
| [saquib20](https://github.com/saquib20) | Frontend: React + Leaflet dashboard |

## Plan

| Phase | Work | Owner |
|---|---|---|
| 1 | Acquire Stuttgart road data from OpenStreetMap | veeravenkatsaikondaiahpalpu-hue |
| 2 | Clean the export into node and road segment CSVs | veeravenkatsaikondaiahpalpu-hue |
| 3 | Store the road network as a graph in Neo4j | veeravenkatsaikondaiahpalpu-hue |
| 4 | Live vehicle state and traffic simulation in Redis | veeravenkatsaikondaiahpalpu-hue |
| 5 | FastAPI + Socket.IO backend: routes on Neo4j, broadcast from Redis | veeravenkatsaikondaiahpalpu-hue |
| 6 | MongoDB service for vehicle records | AbhilashAnuku |
| 7 | React + Leaflet dashboard | saquib20 |
| 8 | Integration and documentation | All |

## Planned stack

| Layer | Technology | Used for |
|---|---|---|
| Graph database | Neo4j | Road network: nearest-node snapping, shortest paths, ETA |
| In-memory store | Redis | Live vehicle positions and speeds |
| Document database | MongoDB | Vehicle records |
| Backend | Python, FastAPI, python-socketio | Routing and real-time broadcast |
| Frontend | React, Leaflet | Live map and vehicle details |

# P01 – Delay-Tolerant Data Collection at the Edge for Precision Irrigation

## 1. Project Overview

This project develops a reliable data collection system for precision irrigation using **Edge Computing**.

In agricultural areas such as Souss-Massa, Morocco, Internet connectivity can be limited or intermittent. Soil-moisture sensors keep generating data even when the farm loses its Internet connection.

Our solution stores sensor readings locally at the Edge, even without Internet access. When connectivity returns, the Edge Service automatically synchronizes the pending readings with the Cloud.

## 2. Problem Statement

Sending all sensor readings directly to a remote Cloud server creates several challenges:

- **Intermittent connectivity:** rural farms may lose their Internet connection.
- **Data loss:** readings may be lost if they cannot be transmitted.
- **Duplicate data:** retrying failed requests can create duplicate records if not handled correctly.
- **Local decisions:** the farm must keep making irrigation decisions even when offline.

The main challenge is to guarantee reliable data collection and synchronization despite temporary outages.

## 3. Proposed Solution

An Edge-to-Cloud architecture based on **Store-and-Forward**:

- Local data collection and storage (SQLite).
- Offline operation.
- Automatic synchronization after reconnection.
- Retry at every synchronization cycle.
- Duplicate prevention using idempotency (`reading_id` is the PRIMARY KEY in the Cloud).
- Local irrigation decision without the Cloud.

The project uses **at-least-once delivery combined with idempotent processing** to obtain an exactly-once storage effect. A reading is never marked `SYNCED` before the Cloud confirms it.

## 4. System Architecture

```text
sensor-simulator --(every 5 s, POST /readings, port 8001)--> edge-service (FastAPI + SQLite)
edge-service     --(every 10 s, POST /readings, port 8002)--> cloud-service (FastAPI + PostgreSQL)
```

| Component | Technology | Role |
| --- | --- | --- |
| Sensor Simulator | Python | Generates one reading every 5 seconds |
| Edge Service | Python, FastAPI, SQLite | Receives, validates, stores readings and decides irrigation |
| Synchronization | Python (background thread) | Sends PENDING readings to the Cloud, oldest first |
| Cloud Service | Python, FastAPI | Receives readings and ignores duplicates |
| Cloud Database | PostgreSQL | Stores synchronized readings |
| Containers | Docker, Docker Compose | Run the whole system |
| Orchestration | Kubernetes (kind) | Deploy the Edge, Cloud and database |

### Contract between Edge and Cloud

Reading JSON: `reading_id` (UUID), `sensor_id`, `soil_moisture`, `temperature`, `timestamp` (UTC ISO 8601).

- Cloud `POST /readings`: new reading -> `201 {"status":"stored"}`; same `reading_id` again -> `200 {"status":"duplicate"}`.
- Cloud `GET /readings` and `GET /health`.
- Edge `POST /readings` and `GET /readings?limit=N` (status counts and rows).
- Local irrigation rule: soil moisture below 30 % -> irrigation ON, otherwise OFF (works without the Cloud).

### Reading status at the Edge

- `PENDING`: saved locally, waiting for the Cloud.
- `SYNCED`: the Cloud confirmed it (HTTP 200 or 201).

### Configuration (environment variables)

| Service | Variable | Default |
| --- | --- | --- |
| Edge | `EDGE_DB_PATH` | `edge.db` |
| Edge | `CLOUD_URL` | `http://localhost:8002/readings` |
| Edge | `SYNC_INTERVAL_SECONDS` | `10` |
| Edge | `SEND_TIMEOUT_SECONDS` | `3` |
| Edge | `SYNC_BATCH_LIMIT` | `500` |
| Edge | `IRRIGATION_THRESHOLD` | `30` |
| Cloud | `DATABASE_URL` | `postgresql://cloud:cloud@localhost:5432/cloud` |
| Simulator | `EDGE_URL` | `http://localhost:8001/readings` |

Inside a container, `localhost` is the container itself. That is why Docker Compose and Kubernetes use service names (`db`, `cloud`, `edge`).

## 5. How to Run

### Option A: Docker Compose

```bash
docker compose up --build        # whole system
docker compose stop cloud        # simulate an outage
docker compose start cloud       # recovery
docker compose stop simulator    # freeze the totals
```

Warning: `docker compose down -v` deletes the volumes (Edge SQLite file and Cloud database).

### Option B: Kubernetes (kind)

```bash
kind create cluster --name irrigation
docker build -t irrigation-cloud:1.0 ./cloud-service
docker build -t irrigation-edge:1.0 ./edge-service
kind load docker-image irrigation-cloud:1.0 irrigation-edge:1.0 --name irrigation

kubectl apply -f kubernetes/database.yaml
kubectl apply -f kubernetes/cloud-deployment.yaml
kubectl apply -f kubernetes/edge-deployment.yaml
kubectl get pods
```

The simulator runs on the host and reaches the Edge through a tunnel:

```bash
kubectl port-forward service/edge 8001:8001
python -u sensor-simulator/main.py
```

Outage test:

```bash
kubectl scale deployment cloud --replicas=0    # outage
kubectl scale deployment cloud --replicas=1    # recovery
```

Notes:

- The Edge uses 1 replica with the `Recreate` strategy, because a SQLite file cannot be shared between two pods.
- If `kube-proxy` crashes with "too many open files" on Linux/WSL, increase the inotify limits (`fs.inotify.max_user_watches=524288`, `fs.inotify.max_user_instances=512`) and recreate the cluster.

### Option C: Local (without containers)

```bash
# Cloud (needs a PostgreSQL database)
cd cloud-service && uvicorn app.main:app --port 8002
# Edge
cd edge-service && uvicorn app.main:app --port 8001
# Simulator
python -u sensor-simulator/main.py
```

## 6. Results

Method used for every outage test: let the system run, stop the Cloud, wait a few minutes (PENDING grows), restart the Cloud (recovery is automatic), stop the simulator, then compare the `reading_id` lists of the Edge and the Cloud.

| Environment | Issue | Generated | Edge SYNCED | Cloud rows | Lost | Duplicates |
| --- | --- | --- | --- | --- | --- | --- |
| Local (uvicorn) | #7 | 134 | 134 | 134 | 0 | 0 |
| Docker Compose | #8 | 87 | 86 | 86 | 0 | 0 |
| Kubernetes (kind) | #9 | not counted | 76 | 76 | 0 | 0 |

Notes:

- Docker: the simulator generated 87 readings but the Edge accepted 86. One reading was lost at startup because the simulator started before the Edge was ready. This happened before the Edge accepted it. It was fixed with a healthcheck and `depends_on: condition: service_healthy`.
- Kubernetes: the Edge and Cloud lists contain 76 identical `reading_id` values (0 lost, 0 extra, 0 duplicates). The number of readings generated by the simulator was not counted.
- Idempotency test (Issue #6, `experiments/performance-tests/send_batch.py`): 100, 500 and 1,000 readings sent, every 10th one sent twice, no duplicate stored.

### Limitations

- The outage is simulated by stopping the Cloud, not by cutting the network.
- One sensor, one run per environment, outages of a few minutes. Long outages with thousands of readings and a crash of the Edge during transmission were not tested.
- "Duplicates = 0" is guaranteed by the PRIMARY KEY (a design property). The real evidence of no loss is the `reading_id` comparison.
- The simulator does not retry a failed send: a reading generated while the Edge is down is lost.
- On Kubernetes the simulator reaches the Edge through `kubectl port-forward`, which is a weak point of the test.
- The restart of the Edge pod (PENDING readings kept on the volume) was not tested.
- Credentials in `docker-compose.yml` and `kubernetes/database.yaml` are development values.

## 7. Experiments Not Done Yet

These experiments are planned but have **not** been performed. No results are claimed.

- Experiment 2: synchronization time for 100, 500 and 1,000 pending readings.
- Experiment 3: FIFO vs Newest First (the storage function supports both orders, but the sync loop always uses oldest first).
- Experiment 4: RAM queue vs SQLite (no RAM queue exists in the code).
- Experiment 5: individual requests vs batch transmission (batch sending does not exist in the code).

## 8. Project Structure

```text
.
├── sensor-simulator/        # Python simulator (+ Dockerfile)
├── edge-service/            # FastAPI + SQLite + synchronization (+ Dockerfile)
├── cloud-service/           # FastAPI + PostgreSQL (+ Dockerfile)
├── kubernetes/              # database.yaml, cloud-deployment.yaml, edge-deployment.yaml
├── experiments/
│   ├── performance-tests/   # send_batch.py, mock_cloud.py
│   └── results/             # outage test results and screenshots
├── docker-compose.yml
├── README.md
└── .gitignore
```

## 9. Implementation Roadmap

- [x] **Step 1:** Create the project structure.
- [x] **Step 2:** Implement the Python sensor simulator.
- [x] **Step 3:** Develop the Edge Service using FastAPI.
- [x] **Step 4:** Implement local SQLite storage.
- [x] **Step 5:** Develop the Cloud API.
- [x] **Step 6:** Configure the PostgreSQL database.
- [x] **Step 7:** Implement Store-and-Forward synchronization.
- [x] **Step 8:** Add retry and idempotency mechanisms.
- [x] **Step 9:** Simulate Internet outages and test reliability.
- [x] **Step 10:** Containerize the applications with Docker.
- [x] **Step 11:** Deploy the system using Kubernetes.

## 10. Scientific Background

This project is inspired by research on Edge Computing in Precision Agriculture.

*A comprehensive review of Edge Computing empowered smart agriculture: Trends, Opportunities and Future directions.* Computers and Electronics in Agriculture (Elsevier). Bibliographic details must be checked against the paper before the final report.

The paper discusses local data processing, lower latency and bandwidth, and better reliability under intermittent connectivity. Our project applies these ideas to one specific problem: reliable sensor data collection and synchronization during Internet outages.

---

**Project:** P01 – Delay-Tolerant Data Collection at the Edge for Precision Irrigation

**Domain:** Cloud Native Architectures, Edge Computing, IoT and Precision Agriculture

**Status:** Core system finished (Edge, Cloud, Docker, Kubernetes, outage tests). Performance experiments 2 to 5 not done.

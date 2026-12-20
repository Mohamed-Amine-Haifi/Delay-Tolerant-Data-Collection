cat > README.md << 'EOF'
# P01 – Delay-Tolerant Data Collection at the Edge for Precision Irrigation

## 1. Project Overview

This project aims to develop a reliable data collection system for precision irrigation using **Edge Computing**.

In agricultural areas such as Souss-Massa, Morocco, Internet connectivity can be limited or intermittent. Soil-moisture sensors may continue generating data even when the farm loses its Internet connection.

Traditional Cloud-based systems depend on network connectivity to transmit sensor readings to remote servers. As a result, temporary network failures can affect data transmission and system reliability.

Our solution uses an Edge Computing architecture to collect and store sensor readings locally, even without Internet access. When connectivity returns, the Edge Service automatically synchronizes the pending readings with the Cloud.

## 2. Problem Statement

Precision irrigation systems use sensors to collect environmental information, such as:

- Soil moisture.
- Soil temperature.
- Air temperature.
- Humidity.

However, sending all sensor readings directly to a remote Cloud server creates several challenges:

- **Intermittent connectivity:** Rural farms may lose their Internet connection.
- **Data loss:** Sensor readings may be lost if they cannot be transmitted.
- **High latency:** Remote processing can delay important decisions.
- **Bandwidth usage:** Continuous transmission consumes network resources.
- **Energy consumption:** Wireless communication uses energy from battery-powered sensors.
- **Duplicate data:** Retrying failed requests can create duplicate records if they are not handled correctly.

The main challenge is to guarantee reliable data collection and synchronization despite temporary Internet outages.

## 3. Proposed Solution

We propose an Edge-to-Cloud architecture based on the **Store-and-Forward** mechanism.

The system stores sensor readings locally at the Edge during Internet outages. When the connection becomes available again, the Edge Service sends the pending readings to the Cloud.

The solution includes:

- Local data collection and storage.
- Offline operation.
- Automatic synchronization after reconnection.
- Retry mechanisms for failed transmissions.
- Duplicate prevention using idempotency.
- Local irrigation decisions without requiring continuous Cloud access.

The main objective is to avoid data loss and maintain reliable communication between the farm and the Cloud.

## 4. System Architecture

The architecture contains six main components:

```text
+----------------------+
|   Sensor Simulator   |
|        Python        |
+----------+-----------+
           |
           v
+----------------------+
|     Edge Service     |
|    Python / FastAPI  |
+----------+-----------+
           |
           v
+----------------------+
|   Local Database     |
|       SQLite         |
+----------+-----------+
           |
           v
+----------------------+
| Synchronization      |
| Service              |
| Retry / Store-Forward|
+----------+-----------+
           |
           | Internet connection
           v
+----------------------+
|      Cloud API       |
|    Python / FastAPI  |
+----------+-----------+
           |
           v
+----------------------+
|   Cloud Database     |
|     PostgreSQL       |
+----------------------+
```

### 4.1 Sensor Simulator

A Python application simulates agricultural sensors. It sends one reading every 5 seconds to the Edge Service.

It generates readings containing:

- Unique reading ID.
- Sensor ID.
- Soil moisture.
- Temperature.
- Timestamp.

### 4.2 Edge Service

The Edge Service runs locally at the farm (port 8001).

Its responsibilities are:

- Receive sensor readings.
- Validate incoming data.
- Save readings locally.
- Apply a basic irrigation rule (soil moisture below 30 % -> irrigation ON, otherwise OFF). It works without the Cloud.
- Manage communication with the Cloud.

### 4.3 Local Database

SQLite is used to store readings at the Edge.

Each reading has a synchronization status:

- `PENDING`: waiting to be sent to the Cloud.
- `SYNCED`: successfully acknowledged by the Cloud.

The database provides persistent storage, so readings remain available after an application restart.

### 4.4 Synchronization Service

A background thread of the Edge Service manages communication with the Cloud. Every 10 seconds it:

1. Retrieves pending readings (oldest first).
2. Sends them to the Cloud, one request per reading (timeout 3 s).
3. If the Cloud is unreachable, stops the cycle and keeps the readings `PENDING` (retry at the next cycle).
4. Marks a reading as `SYNCED` only after the Cloud acknowledges it (HTTP 200 or 201).

### 4.5 Cloud API

The Cloud API (port 8002) receives readings from Edge devices.

- New reading -> `201 {"status":"stored"}`.
- Same `reading_id` again -> `200 {"status":"duplicate"}`.
- Also `GET /readings` and `GET /health`.

### 4.6 Cloud Database

PostgreSQL stores the synchronized readings. `reading_id` is the PRIMARY KEY, which prevents duplicates.

### 4.7 Configuration (environment variables)

| Service | Variable | Default |
| --- | --- | --- |
| Edge | `EDGE_DB_PATH` | `edge.db` |
| Edge | `CLOUD_URL` | `http://localhost:8002/readings` |
| Edge | `SYNC_INTERVAL_SECONDS` | `10` |
| Edge | `SEND_TIMEOUT_SECONDS` | `3` |
| Edge | `SYNC_BATCH_LIMIT` | `500` (readings read per cycle) |
| Edge | `IRRIGATION_THRESHOLD` | `30` |
| Cloud | `DATABASE_URL` | `postgresql://cloud:cloud@localhost:5432/cloud` |
| Simulator | `EDGE_URL` | `http://localhost:8001/readings` |

Inside a container, `localhost` is the container itself. That is why Docker Compose and Kubernetes use service names (`db`, `cloud`, `edge`).

## 5. System Operation

The system has three main operating modes.

### Normal Operation – Internet Available

1. A sensor generates a reading.
2. The Edge Service receives it.
3. The reading is stored in SQLite.
4. The Edge sends it to the Cloud.
5. The Cloud stores the reading in PostgreSQL.
6. The Cloud sends an acknowledgment.
7. The Edge marks the reading as `SYNCED`.

### Offline Operation – Internet Unavailable

1. Sensors continue generating readings.
2. The Edge Service receives them.
3. Readings are saved in SQLite as `PENDING`.
4. Local irrigation decisions continue.
5. Readings remain stored until connectivity returns.

### Recovery Operation – Internet Restored

1. The Edge Service detects Cloud availability.
2. It retrieves pending readings.
3. It sends them to the Cloud.
4. The Cloud checks their unique IDs.
5. New readings are stored; duplicates do not create additional records.
6. Acknowledged readings are marked as `SYNCED`.

## 6. Reliability Mechanisms

### Store-and-Forward

Sensor readings are stored locally when the Internet is unavailable and forwarded to the Cloud later.

### Retry Mechanism

If a transmission fails or an acknowledgment is not received, the Edge Service tries again at the next cycle.

### Idempotency

Each reading has a unique identifier.

The Cloud uses this identifier to recognize repeated requests and prevent duplicate database records.

The project uses an **at-least-once delivery strategy combined with idempotent processing** to achieve an exactly-once storage effect.

A reading must never be marked as synchronized before the Cloud acknowledges it.

## 7. Technologies

| Component             | Technology              | Purpose                      |
| --------------------- | ----------------------- | ---------------------------- |
| Sensor Simulator      | Python                  | Generate sensor readings     |
| Edge Service          | Python, FastAPI         | Receive and process readings |
| Local Database        | SQLite                  | Offline persistent storage   |
| Synchronization       | Python                  | Synchronize pending readings |
| Cloud API             | Python, FastAPI         | Receive readings             |
| Cloud Database        | PostgreSQL              | Store historical readings    |
| Containerization      | Docker, Docker Compose  | Package and run applications |
| Orchestration         | Kubernetes (kind)       | Deploy and manage services   |
| Version Control       | Git, GitHub             | Manage project source code   |
| Monitoring (Optional) | Prometheus, Grafana     | Not implemented              |

## 8. Project Structure

```text
precision-irrigation/
│
├── sensor-simulator/
│   ├── main.py
│   ├── Dockerfile
│   └── requirements.txt
│
├── edge-service/
│   ├── app/
│   │   ├── main.py
│   │   ├── irrigation.py
│   │   ├── storage.py
│   │   └── synchronization.py
│   ├── Dockerfile
│   └── requirements.txt
│
├── cloud-service/
│   ├── app/
│   │   ├── main.py
│   │   ├── database.py
│   │   └── models.py
│   ├── Dockerfile
│   └── requirements.txt
│
├── kubernetes/
│   ├── edge-deployment.yaml
│   ├── cloud-deployment.yaml
│   └── database.yaml
│
├── experiments/
│   ├── performance-tests/
│   └── results/
│
├── docker-compose.yml
├── README.md
└── .gitignore
```

## 9. How to Run

### Docker Compose

```bash
docker compose up --build
docker compose stop cloud       # simulate an outage
docker compose start cloud      # recovery
docker compose stop simulator   # freeze the totals
```

Warning: `docker compose down -v` deletes the volumes (Edge SQLite file and Cloud database).

### Kubernetes (kind)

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
- If `kube-proxy` crashes with "too many open files" on Linux/WSL, raise `fs.inotify.max_user_watches` to 524288 and `fs.inotify.max_user_instances` to 512, then recreate the cluster.

## 10. Results Obtained So Far

The outage test (Experiment 1) was run in three environments. Method: let the system run, stop the Cloud, wait a few minutes (PENDING grows), restart the Cloud (recovery is automatic), stop the simulator, then compare the `reading_id` lists of the Edge and the Cloud.

| Environment       | Issue | Generated   | Edge SYNCED | Cloud rows | Lost | Duplicates |
| ----------------- | ----- | ----------- | ----------- | ---------- | ---- | ---------- |
| Local (uvicorn)   | #7    | 134         | 134         | 134        | 0    | 0          |
| Docker Compose    | #8    | 87          | 86          | 86         | 0    | 0          |
| Kubernetes (kind) | #9    | not counted | 76          | 76         | 0    | 0          |

- **Docker:** the simulator generated 87 readings but the Edge accepted 86. One reading was lost at startup because the simulator started before the Edge was ready (before the Edge accepted it). It was fixed with a healthcheck and `depends_on: condition: service_healthy`.
- **Kubernetes:** the Edge and the Cloud contain the same 76 `reading_id` values (0 lost, 0 extra, 0 duplicates). During the outage, PENDING grew from 7 to 19 and returned to 0 automatically after the Cloud came back.
- **Idempotency test (Issue #6):** 100, 500 and 1,000 readings sent, every 10th one sent twice, no duplicate stored.

### Limitations

- The outage is simulated by stopping the Cloud, not by cutting the network.
- One sensor, one run per environment, outages of a few minutes. Long outages with thousands of readings and a crash of the Edge during transmission were not tested.
- "Duplicates = 0" is guaranteed by the PRIMARY KEY (a design property). The real evidence of no loss is the `reading_id` comparison.
- The simulator does not retry a failed send: a reading generated while the Edge is down is lost.
- On Kubernetes the simulator reaches the Edge through `kubectl port-forward`, which is a weak point of the test.
- The number of readings generated by the simulator on Kubernetes was not counted, and the restart of the Edge pod was not tested.
- Credentials in `docker-compose.yml` and `kubernetes/database.yaml` are development values.

## 11. Experimental Evaluation

Experiment 1 is done (see section 10). Experiments 2 to 5 are **planned but not done yet**. No results are claimed for them.

### Experiment 1 – Reliability Under Internet Outages (done)

Simulate Internet disconnections and measure:

- Number of generated readings.
- Number of readings received by the Cloud.
- Number of lost readings.
- Number of duplicate records.

### Experiment 2 – Synchronization Performance (not done)

Test different numbers of pending readings:

- 100 readings.
- 500 readings.
- 1,000 readings.

Measure the time required to synchronize the data after reconnection.

### Experiment 3 – Synchronization Strategies (not done)

Compare:

- FIFO (First In, First Out): older readings are sent first.
- Newest First: more recent readings are sent first.

Evaluate their performance and suitability for irrigation monitoring. (The storage function supports both orders, but the synchronization loop currently always sends the oldest first.)

### Experiment 4 – Storage Strategies (not done)

Compare:

- RAM-based queue.
- Persistent disk storage using SQLite.

Evaluate reliability, data persistence and resource consumption. (No RAM queue exists in the code yet.)

### Experiment 5 – Transmission Strategies (not done)

Compare individual HTTP requests with batch transmission.

Measure synchronization time, throughput and bandwidth usage. (Batch sending does not exist in the code yet.)

### Evaluation Metrics

The main metrics are:

- Data delivery ratio.
- Data loss rate.
- Duplicate record count.
- Synchronization time.
- Throughput.
- Queue length.
- CPU and RAM consumption.
- Network bandwidth usage.

## 12. Implementation Roadmap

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

## 13. Scientific Background

This project is inspired by research on Edge Computing in Precision Agriculture.

**Paper 1:**

*A comprehensive review of Edge Computing empowered smart agriculture: Trends, Opportunities and Future directions.*

Published in: Computers and Electronics in Agriculture (Elsevier).

The paper discusses the benefits of Edge Computing in agriculture, including:

- Local data processing.
- Reduced communication latency.
- Lower bandwidth requirements.
- Reduced communication energy consumption.
- Improved reliability under intermittent connectivity.
- Local agricultural decisions.

Our project applies these general Edge Computing principles to a specific problem: reliable sensor data collection and synchronization during Internet outages.

## 14. Expected Results

At the end of the project, we aim to demonstrate a working Edge-to-Cloud system that:

- Collects agricultural sensor readings.
- Continues operating when the Internet is unavailable.
- Stores readings safely at the Edge.
- Synchronizes pending data after reconnection.
- Prevents duplicate records.
- Measures synchronization performance and data reliability.

**Main objective:** Build a reliable data collection architecture that allows agricultural farms to continue collecting and storing sensor data even when Internet connectivity is unavailable.

---

**Project:** P01 – Delay-Tolerant Data Collection at the Edge for Precision Irrigation

**Domain:** Cloud Native Architectures, Edge Computing, IoT and Precision Agriculture

**Status:** Core system finished (Edge, Cloud, Docker, Kubernetes, outage tests). 

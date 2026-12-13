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

The proposed architecture contains six main components:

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

A Python application simulates agricultural sensors.

It generates readings containing:

- Unique reading ID.
- Sensor ID.
- Soil moisture.
- Temperature.
- Timestamp.

### 4.2 Edge Service

The Edge Service runs locally at the farm.

Its responsibilities are:

- Receive sensor readings.
- Validate incoming data.
- Save readings locally.
- Apply basic irrigation rules.
- Manage communication with the Cloud.

### 4.3 Local Database

SQLite is used to store readings at the Edge.

Each reading has a synchronization status:

- `PENDING`: waiting to be sent to the Cloud.
- `SYNCED`: successfully acknowledged by the Cloud.

The database provides persistent storage, so readings remain available after an application restart.

### 4.4 Synchronization Service

This component manages communication between the Edge and the Cloud.

It:

1. Checks whether the Cloud is reachable.
2. Retrieves pending readings.
3. Sends readings to the Cloud.
4. Retries failed transmissions.
5. Marks readings as synchronized only after acknowledgment.

### 4.5 Cloud API

The Cloud API receives readings from Edge devices.

It validates the data and checks reading IDs to prevent duplicate records.

### 4.6 Cloud Database

PostgreSQL stores the synchronized readings for historical analysis and future applications.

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

If a transmission fails or an acknowledgment is not received, the Edge Service tries again.

### Idempotency

Each reading has a unique identifier.

The Cloud uses this identifier to recognize repeated requests and prevent duplicate database records.

The project uses an **at-least-once delivery strategy combined with idempotent processing** to achieve an exactly-once storage effect.

A reading must never be marked as synchronized before the Cloud acknowledges it.

## 7. Technologies

| Component             | Technology          | Purpose                      |
| --------------------- | ------------------- | ---------------------------- |
| Sensor Simulator      | Python              | Generate sensor readings     |
| Edge Service          | Python, FastAPI     | Receive and process readings |
| Local Database        | SQLite              | Offline persistent storage   |
| Synchronization       | Python              | Synchronize pending readings |
| Cloud API             | Python, FastAPI     | Receive readings             |
| Cloud Database        | PostgreSQL          | Store historical readings    |
| Containerization      | Docker              | Package applications         |
| Orchestration         | Kubernetes          | Deploy and manage services   |
| Version Control       | Git, GitHub         | Manage project source code   |
| Monitoring (Optional) | Prometheus, Grafana | Monitor system performance   |

## 8. Project Structure

The planned repository structure is:

```text
precision-irrigation/
│
├── sensor-simulator/
│   ├── main.py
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
│   └── performance-tests/
│
├── docker-compose.yml
├── README.md
└── .gitignore
```

## 9. Experimental Evaluation

The system will be evaluated through different experiments.

### Experiment 1 – Reliability Under Internet Outages

Simulate Internet disconnections and measure:

- Number of generated readings.
- Number of readings received by the Cloud.
- Number of lost readings.
- Number of duplicate records.

### Experiment 2 – Synchronization Performance

Test different numbers of pending readings:

- 100 readings.
- 500 readings.
- 1,000 readings.

Measure the time required to synchronize the data after reconnection.

### Experiment 3 – Synchronization Strategies

Compare:

- FIFO (First In, First Out): older readings are sent first.
- Newest First: more recent readings are sent first.

Evaluate their performance and suitability for irrigation monitoring.

### Experiment 4 – Storage Strategies

Compare:

- RAM-based queue.
- Persistent disk storage using SQLite.

Evaluate reliability, data persistence and resource consumption.

### Experiment 5 – Transmission Strategies

Compare individual HTTP requests with batch transmission.

Measure synchronization time, throughput and bandwidth usage.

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

## 10. Implementation Roadmap

The project will be developed progressively.

- [ ] **Step 1:** Create the project structure.
- [ ] **Step 2:** Implement the Python sensor simulator.
- [ ] **Step 3:** Develop the Edge Service using FastAPI.
- [ ] **Step 4:** Implement local SQLite storage.
- [ ] **Step 5:** Develop the Cloud API.
- [ ] **Step 6:** Configure the PostgreSQL database.
- [ ] **Step 7:** Implement Store-and-Forward synchronization.
- [ ] **Step 8:** Add retry and idempotency mechanisms.
- [ ] **Step 9:** Simulate Internet outages and test reliability.
- [ ] **Step 10:** Containerize the applications with Docker.
- [ ] **Step 11:** Deploy the system using Kubernetes.
- [ ] **Step 12:** Perform experiments and analyze results.

## 11. Scientific Background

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

## 12. Expected Results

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

**Status:** Initial design and implementation phase.

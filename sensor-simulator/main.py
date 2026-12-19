import os
import random
import time
import uuid
from datetime import datetime, timezone

import requests

EDGE_URL = os.getenv("EDGE_URL", "http://localhost:8001/readings")
SENSOR_ID = "sensor-01"
INTERVAL_SECONDS = 5


def generate_reading():
    return {
        "reading_id": str(uuid.uuid4()),
        "sensor_id": SENSOR_ID,
        "soil_moisture": round(random.uniform(10.0, 60.0), 2),
        "temperature": round(random.uniform(15.0, 40.0), 2),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def main():
    print("Sensor simulator started. Press Ctrl+C to stop.")
    while True:
        reading = generate_reading()
        print("Generated:", reading)
        try:
            response = requests.post(EDGE_URL, json=reading, timeout=3)
            print("Edge answered:", response.status_code)
        except requests.exceptions.RequestException:
            print("Edge is not available. Reading not sent.")
        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nSimulator stopped.")
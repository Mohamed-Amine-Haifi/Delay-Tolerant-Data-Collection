"""TEMPORARY mock Cloud, only to test the Edge synchronization.
Keeps readings in memory. Replaced by the real cloud-service later.

Set MOCK_FAIL=1 to make it answer HTTP 500 (simulates a Cloud error).
"""
import os

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Mock Cloud (temporary)")
seen_ids: set[str] = set()


class Reading(BaseModel):
    reading_id: str
    sensor_id: str
    soil_moisture: float
    temperature: float
    timestamp: str


@app.post("/readings")
def receive(reading: Reading):
    if os.getenv("MOCK_FAIL") == "1":
        raise HTTPException(status_code=500, detail="simulated cloud error")
    if reading.reading_id in seen_ids:
        return {"status": "duplicate", "reading_id": reading.reading_id}
    seen_ids.add(reading.reading_id)
    return {"status": "stored", "reading_id": reading.reading_id}


@app.get("/count")
def count():
    return {"stored": len(seen_ids)}
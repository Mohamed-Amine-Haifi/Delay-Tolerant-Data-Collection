"""Cloud HTTP service: receives readings from Edge and stores them idempotently."""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Response

from .database import CloudStore
from .models import ReadingIn, ReadingOut


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.store = CloudStore(os.getenv("CLOUD_DB_PATH", "cloud.db"))
    yield
    app.state.store.close()


app = FastAPI(title="Cloud Service", lifespan=lifespan)


@app.post("/readings", response_model=ReadingOut, status_code=201)
def receive_reading(reading: ReadingIn, response: Response):
    inserted = app.state.store.insert_if_new(
        reading.reading_id,
        reading.sensor_id,
        reading.soil_moisture,
        reading.temperature,
        reading.timestamp.isoformat(),
    )
    if inserted:
        return ReadingOut(reading_id=reading.reading_id, status="stored")

    response.status_code = 200
    return ReadingOut(reading_id=reading.reading_id, status="duplicate")


@app.get("/readings")
def list_readings(limit: int = Query(100, ge=1, le=1000)):
    return {"readings": app.state.store.list_readings(limit)}


@app.get("/health")
def health():
    return {"status": "ok", "stored_readings": app.state.store.count()}

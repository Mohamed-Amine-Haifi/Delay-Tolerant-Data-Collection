import logging
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Query, Response, status
from pydantic import BaseModel, Field

from . import storage, synchronization

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    storage.init_db()
    synchronization.start_sync_loop()
    yield
    synchronization.stop_sync_loop()


app = FastAPI(title="Edge Service", lifespan=lifespan)

class Reading(BaseModel):
    reading_id: str = Field(min_length=1)
    sensor_id: str = Field(min_length=1)
    soil_moisture: float = Field(ge=0, le=100)
    temperature: float
    timestamp: str


@app.post("/readings", status_code=status.HTTP_201_CREATED)
def receive_reading(reading: Reading, response: Response):
    inserted = storage.save_reading(reading.model_dump())
    if not inserted:
        # Same reading_id received again: no new row, still a success.
        response.status_code = status.HTTP_200_OK
        return {"status": "duplicate", "reading_id": reading.reading_id}
    return {"status": "stored", "reading_id": reading.reading_id}


@app.get("/readings")
def list_readings(
    sync_status: Literal["PENDING", "SYNCED"] | None = Query(None, alias="status"),
    limit: int = Query(100, ge=1, le=1000),
):
    return {
        "counts": storage.count_readings(),
        "readings": storage.get_readings(status=sync_status, limit=limit),
    }
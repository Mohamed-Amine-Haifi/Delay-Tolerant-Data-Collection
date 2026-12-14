from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Edge Service")


class Reading(BaseModel):
    reading_id: str
    sensor_id: str
    soil_moisture: float
    temperature: float
    timestamp: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/readings")
def receive_reading(reading: Reading):
    print("Received:", reading)
    return {"message": "Reading received", "reading_id": reading.reading_id}
"""Cloud storage on PostgreSQL. reading_id is the primary key, so repeated deliveries cannot create duplicate rows."""
import os
from datetime import datetime

import psycopg

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://cloud:cloud@localhost:5432/cloud")

SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    reading_id    TEXT PRIMARY KEY,
    sensor_id     TEXT NOT NULL,
    soil_moisture DOUBLE PRECISION NOT NULL,
    temperature   DOUBLE PRECISION NOT NULL,
    timestamp     TIMESTAMPTZ NOT NULL,
    received_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""

COLUMNS = ["reading_id", "sensor_id", "soil_moisture", "temperature", "timestamp", "received_at"]


class CloudStore:
    def __init__(self, url: str = DATABASE_URL):
        self._conn = psycopg.connect(url, autocommit=True)
        self._conn.execute(SCHEMA)

    def close(self) -> None:
        self._conn.close()

    def insert_if_new(self, reading_id: str, sensor_id: str, soil_moisture: float,
                      temperature: float, timestamp: str) -> bool:
        """Returns True if the reading was stored now, False if it already existed."""
        cursor = self._conn.execute(
            "INSERT INTO readings (reading_id, sensor_id, soil_moisture, temperature, timestamp) "
            "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (reading_id) DO NOTHING",
            (reading_id, sensor_id, soil_moisture, temperature, datetime.fromisoformat(timestamp)),
        )
        return cursor.rowcount == 1

    def list_readings(self, limit: int = 100) -> list[dict]:
        """Most recently received readings first."""
        rows = self._conn.execute(
            f"SELECT {', '.join(COLUMNS)} FROM readings ORDER BY received_at DESC LIMIT %s",
            (limit,),
        ).fetchall()
        return [dict(zip(COLUMNS, row)) for row in rows]

    def count(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0]

"""Cloud storage. reading_id is the primary key, so repeated deliveries cannot create duplicate rows."""
import sqlite3
import threading
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    reading_id    TEXT PRIMARY KEY,
    sensor_id     TEXT NOT NULL,
    soil_moisture REAL NOT NULL,
    temperature   REAL NOT NULL,
    timestamp     TEXT NOT NULL,
    received_at   TEXT NOT NULL
);
"""

COLUMNS = ("reading_id", "sensor_id", "soil_moisture", "temperature", "timestamp", "received_at")


class CloudStore:
    def __init__(self, db_path: str):
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._lock = threading.Lock()  # one connection shared by FastAPI's threads
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(SCHEMA)

    def close(self) -> None:
        self._conn.close()

    def insert_if_new(self, reading_id: str, sensor_id: str, soil_moisture: float,
                      temperature: float, timestamp: str) -> bool:
        """Returns True if the reading was stored now, False if it already existed."""
        received_at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        with self._lock, self._conn:
            cursor = self._conn.execute(
                "INSERT INTO readings "
                "(reading_id, sensor_id, soil_moisture, temperature, timestamp, received_at) "
                "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(reading_id) DO NOTHING",
                (reading_id, sensor_id, soil_moisture, temperature, timestamp, received_at),
            )
        return cursor.rowcount == 1

    def list_readings(self, limit: int = 100) -> list[dict]:
        """Most recently received readings first."""
        with self._lock:
            rows = self._conn.execute(
                f"SELECT {', '.join(COLUMNS)} FROM readings ORDER BY received_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(zip(COLUMNS, row)) for row in rows]

    def count(self) -> int:
        with self._lock:
            return self._conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0]

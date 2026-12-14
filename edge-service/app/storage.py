"""Local persistent storage for the Edge service (SQLite).

Every reading is saved here first. Status:
  PENDING = saved on the farm, not yet confirmed by the Cloud
  SYNCED  = the Cloud confirmed it
"""
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

DB_PATH = os.getenv("EDGE_DB_PATH", "edge.db")

PENDING = "PENDING"
SYNCED = "SYNCED"


def _connect() -> sqlite3.Connection:
    # One short-lived connection per call: safe with FastAPI's thread pool.
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with closing(_connect()) as conn, conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS readings (
                reading_id    TEXT PRIMARY KEY,
                sensor_id     TEXT NOT NULL,
                soil_moisture REAL NOT NULL,
                temperature   REAL NOT NULL,
                timestamp     TEXT NOT NULL,
                status        TEXT NOT NULL DEFAULT 'PENDING'
                              CHECK (status IN ('PENDING', 'SYNCED')),
                received_at   TEXT NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_readings_status ON readings(status)")


def save_reading(reading: dict) -> bool:
    """Save a reading as PENDING.

    Returns True if a new row was inserted, False if reading_id already
    existed (duplicate: nothing is changed, so a SYNCED reading stays SYNCED).
    """
    with closing(_connect()) as conn, conn:
        cursor = conn.execute(
            """
            INSERT OR IGNORE INTO readings
                (reading_id, sensor_id, soil_moisture, temperature,
                 timestamp, status, received_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                reading["reading_id"],
                reading["sensor_id"],
                reading["soil_moisture"],
                reading["temperature"],
                reading["timestamp"],
                PENDING,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        return cursor.rowcount == 1


def get_readings(status: str | None = None, limit: int = 100) -> list[dict]:
    query = "SELECT * FROM readings"
    params: list = []
    if status:
        query += " WHERE status = ?"
        params.append(status)
    query += " ORDER BY timestamp DESC LIMIT ?"
    params.append(limit)
    with closing(_connect()) as conn:
        return [dict(row) for row in conn.execute(query, params).fetchall()]


def count_readings() -> dict:
    with closing(_connect()) as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS n FROM readings GROUP BY status"
        ).fetchall()
    counts = {PENDING: 0, SYNCED: 0}
    counts.update({row["status"]: row["n"] for row in rows})
    counts["total"] = counts[PENDING] + counts[SYNCED]
    return counts
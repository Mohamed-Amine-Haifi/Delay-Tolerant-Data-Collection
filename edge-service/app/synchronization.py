"""Store-and-Forward synchronization (Edge -> Cloud).

Every SYNC_INTERVAL_SECONDS a background thread:
  1. reads PENDING readings from SQLite (oldest first),
  2. sends each one to the Cloud,
  3. marks it SYNCED only if the Cloud answers "stored" or "duplicate".

Any error or timeout -> the reading stays PENDING and is retried next cycle.
"""
import logging
import os
import threading

import requests

from . import storage

logger = logging.getLogger("edge.sync")

CLOUD_URL = os.getenv("CLOUD_URL", "http://localhost:8002/readings")
SYNC_INTERVAL_SECONDS = float(os.getenv("SYNC_INTERVAL_SECONDS", "10"))
SEND_TIMEOUT_SECONDS = float(os.getenv("SEND_TIMEOUT_SECONDS", "3"))
BATCH_LIMIT = int(os.getenv("SYNC_BATCH_LIMIT", "500"))

ACCEPTED_STATUSES = {"stored", "duplicate"}
SENT_FIELDS = ("reading_id", "sensor_id", "soil_moisture", "temperature", "timestamp")

_stop_event = threading.Event()
_thread: threading.Thread | None = None


def _send_reading(session: requests.Session, reading: dict) -> bool:
    """Send one reading. True only if the Cloud clearly confirmed it.

    Raises requests.exceptions.RequestException if the Cloud is unreachable.
    """
    payload = {field: reading[field] for field in SENT_FIELDS}
    response = session.post(CLOUD_URL, json=payload, timeout=SEND_TIMEOUT_SECONDS)
    if response.status_code not in (200, 201):
        logger.warning(
            "Cloud refused reading %s (HTTP %s)",
            reading["reading_id"], response.status_code,
        )
        return False
    try:
        body = response.json()
    except ValueError:
        logger.warning("Cloud answer is not JSON for reading %s", reading["reading_id"])
        return False
    return (
        body.get("status") in ACCEPTED_STATUSES
        and body.get("reading_id") == reading["reading_id"]
    )


def sync_once() -> tuple[int, int]:
    """Run one synchronization cycle. Returns (sent, failed)."""
    pending = storage.get_pending(limit=BATCH_LIMIT, order="oldest")
    if not pending:
        return 0, 0

    sent = 0
    failed = 0
    with requests.Session() as session:
        for index, reading in enumerate(pending):
            try:
                confirmed = _send_reading(session, reading)
            except requests.exceptions.RequestException as exc:
                # Cloud unreachable: stop this cycle, retry in the next one.
                failed += len(pending) - index
                logger.warning("Cloud unreachable (%s). Stopping this cycle.", type(exc).__name__)
                break

            if confirmed:
                storage.mark_synced(reading["reading_id"])
                sent += 1
            else:
                failed += 1

    logger.info("Sync cycle: %d sent, %d failed (still PENDING)", sent, failed)
    return sent, failed


def _run_loop() -> None:
    logger.info("Sync loop started (every %.0f s, cloud: %s)", SYNC_INTERVAL_SECONDS, CLOUD_URL)
    while not _stop_event.is_set():
        try:
            sync_once()
        except Exception:  # the loop must never die
            logger.exception("Unexpected error in sync cycle")
        _stop_event.wait(SYNC_INTERVAL_SECONDS)
    logger.info("Sync loop stopped")


def start_sync_loop() -> None:
    global _thread
    if _thread is not None and _thread.is_alive():
        return
    _stop_event.clear()
    _thread = threading.Thread(target=_run_loop, name="edge-sync", daemon=True)
    _thread.start()


def stop_sync_loop() -> None:
    _stop_event.set()
    if _thread is not None:
        _thread.join(timeout=SEND_TIMEOUT_SECONDS + 2)
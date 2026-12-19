"""Send batches of readings to the Cloud, resend some on purpose, and verify no duplicates are stored."""
import argparse
import sys
import uuid
from datetime import datetime, timedelta, timezone

import requests


def stored_count(base: str) -> int:
    """Number of rows in the Cloud database, read from /health."""
    return requests.get(f"{base}/health", timeout=5).json()["stored_readings"]


def make_reading(i: int, start: datetime) -> dict:
    return {
        "reading_id": str(uuid.uuid4()),
        "sensor_id": f"sensor-{i % 3 + 1:02d}",
        "soil_moisture": round(20 + (i * 7) % 60, 2),
        "temperature": round(15 + (i * 3) % 15, 2),
        "timestamp": (start + timedelta(seconds=5 * i)).isoformat(),
    }


def run(base: str, n: int, dup_every: int) -> bool:
    session = requests.Session()
    readings = [make_reading(i, datetime.now(timezone.utc)) for i in range(n)]
    resends = readings[::dup_every]  # resend every Nth reading once

    before = stored_count(base)
    stored = duplicate = errors = 0
    for reading in readings + resends:
        resp = session.post(f"{base}/readings", json=reading, timeout=5)
        if resp.status_code == 201:
            stored += 1
        elif resp.status_code == 200 and resp.json().get("status") == "duplicate":
            duplicate += 1
        else:
            errors += 1
    after = stored_count(base)

    rows_added = after - before
    ok = (stored == n and duplicate == len(resends)
          and errors == 0 and rows_added == n)
    print(f"N={n:<5} sent={n + len(resends):<5} stored={stored:<5} "
          f"duplicate={duplicate:<4} errors={errors:<3} rows_added={rows_added:<5} "
          f"{'PASS' if ok else 'FAIL'}")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8002")
    parser.add_argument("--sizes", type=int, nargs="+", default=[100, 500, 1000])
    parser.add_argument("--dup-every", type=int, default=10)
    args = parser.parse_args()

    results = [run(args.url, n, args.dup_every) for n in args.sizes]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())

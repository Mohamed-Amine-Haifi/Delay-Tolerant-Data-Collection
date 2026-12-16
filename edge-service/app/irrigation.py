"""Local irrigation rule. It runs on the Edge and does not need the Cloud.

Rule: soil_moisture < threshold -> ON, otherwise OFF.
The default threshold (30 %) is an example, not an agronomic value.
"""
import os

THRESHOLD = float(os.getenv("IRRIGATION_THRESHOLD", "30"))

ON = "ON"
OFF = "OFF"


def decide(soil_moisture: float) -> str:
    """Return the irrigation decision for one soil moisture value (in %)."""
    return ON if soil_moisture < THRESHOLD else OFF
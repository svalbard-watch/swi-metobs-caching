"""The job's heartbeat: one GET to a monitoring URL after a successful run.

A monitoring service (an uptime check that expects a ping every N minutes) then raises an alert
when the job stops updating, even if it fails before writing anything and leaves the old data
online. Same behaviour as SWI_SEAICE_MONITORING_ENDPOINT in swi-mapcache-seaice.
"""

import os

import requests
from loguru import logger

MONITORING_ENV = "SWI_METOBS_MONITORING_ENDPOINT"
TIMEOUT_SECONDS = 10


def ping_monitoring(env=MONITORING_ENV):
    """GET the URL in `env`, if set. A failed ping is logged and never fails the job."""
    endpoint = os.getenv(env)
    if not endpoint:
        logger.warning(f"{env} is not set, no heartbeat sent")
        return None
    try:
        response = requests.get(endpoint, timeout=TIMEOUT_SECONDS)
    except requests.RequestException as error:
        logger.error(
            f"Heartbeat to the monitoring endpoint failed: {error.__class__.__name__}"
        )
        return None
    logger.info(
        f"Heartbeat sent, the monitoring endpoint answered {response.status_code}"
    )
    return response.status_code

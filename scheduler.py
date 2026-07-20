"""
Runs the digest automatically on a schedule (default: 8am and 8pm daily).

Usage:
    python scheduler.py

This uses the lightweight `schedule` library rather than a full cron
implementation - enough to demonstrate recurring, unattended execution
without pulling in a heavier job-scheduling framework.
"""

import time
import logging
import schedule

from main import run_digest_once

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s")
logger = logging.getLogger("scheduler")


def job():
    logger.info("Scheduled digest run starting...")
    try:
        run_digest_once()
    except Exception:
        logger.exception("Scheduled run failed unexpectedly")


if __name__ == "__main__":
    schedule.every().day.at("08:00").do(job)
    schedule.every().day.at("20:00").do(job)

    logger.info("Scheduler started. Digest will run at 08:00 and 20:00 daily.")
    logger.info("Running once now so you don't have to wait...")
    job()

    while True:
        schedule.run_pending()
        time.sleep(30)

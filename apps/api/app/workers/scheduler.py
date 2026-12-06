"""Minimal, dependency-free periodic scheduler.

Run exactly one instance (the ``worker`` service in docker-compose). When Redis is
configured a lock key prevents two schedulers from running the same job at once.
"""
from __future__ import annotations

import argparse
import logging
import signal
import time

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.workers.jobs import JOBS, run_job

log = logging.getLogger("worker")

SCHEDULE = {  # job → interval seconds
    "purge_expired_tokens": 6 * 3600,
    "cleanup_scan_images": 6 * 3600,
    "reading_reminders": 24 * 3600,
    "goal_check": 24 * 3600,
}
_running = True


def _lock(name: str, ttl: int) -> bool:
    url = get_settings().redis_url
    if not url:
        return True
    try:
        import redis
        return bool(redis.Redis.from_url(url, socket_timeout=2).set(f"job-lock:{name}", "1", nx=True, ex=ttl))
    except Exception:
        return True


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", choices=sorted(JOBS))
    args = ap.parse_args()
    s = get_settings()
    configure_logging(s.log_level, s.log_json)
    if args.once:
        print(run_job(args.once))
        return

    def stop(*_):
        global _running
        _running = False
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    next_run = {name: time.time() + 30 for name in SCHEDULE}
    log.info("worker started: %s", ", ".join(SCHEDULE))
    while _running:
        now = time.time()
        for name, interval in SCHEDULE.items():
            if now >= next_run[name]:
                next_run[name] = now + interval
                if _lock(name, interval - 60):
                    log.info("running %s → %s", name, run_job(name))
        time.sleep(5)
    log.info("worker stopped")


if __name__ == "__main__":
    main()

"""Run saved topics once, poll a schedule once, or keep polling."""

import argparse
import logging
import time

from sqlalchemy.exc import SQLAlchemyError

from database import operations
from database.connection import init_db
from services import collection, pubmed


def main(due=False):
    init_db()
    since = collection.claim_due() if due else None
    if due and since is None:
        return 0
    topics = operations.get_topics()
    failures = 0
    for topic in topics:
        try:
            status, message = collection.collect(topic, "Scheduled" if due else "Batch", since)
        except SQLAlchemyError:
            status, message = "Failed", "Database unavailable for collection log"
        print(f"{topic['name']}: {message}", flush=True)
        failures += status in ("Failed", "Partial")
    print(f"{len(topics)} topics processed | {failures} failed or incomplete", flush=True)
    return int(bool(failures))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--due", action="store_true", help="Check for a due collection once")
    flags.add_argument("--watch", action="store_true", help="Poll every minute until stopped")
    args = parser.parse_args()
    if not args.watch:
        raise SystemExit(main(args.due))
    print("Checking the saved schedule every minute. Ctrl+C stops this worker.", flush=True)
    try:
        while True:
            try:
                main(due=True)
            except SQLAlchemyError:
                logging.getLogger("biosearch.worker").error(
                    "Database check failed. Retrying in one minute."
                )
            time.sleep(60)
    except KeyboardInterrupt:
        print("Worker stopped.")

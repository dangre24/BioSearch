"""Shared saved-topic collection and persistent UTC scheduling."""

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update

from database import operations
from database.models import (
    CollectionRun, CollectionSchedule, Publication, SearchHistory, SearchPublication,
)
from services import pubmed, settings


def utc_now():
    # SQLite returns naive datetimes. Use UTC consistently at the storage boundary.
    return datetime.now(timezone.utc).replace(tzinfo=None)


def configure(hours):
    if hours not in (0, 1, 24, 168):
        raise ValueError("Choose off, hourly, daily or weekly.")
    with operations.SessionLocal.begin() as session:
        row = session.get(CollectionSchedule, 1)
        if row is None:
            row = CollectionSchedule(id=1)
            session.add(row)
        row.hours = hours
        row.next_due = utc_now() + timedelta(hours=hours) if hours else None


def schedule():
    with operations.SessionLocal() as session:
        row = session.get(CollectionSchedule, 1)
        return (row.hours, row.next_due, row.last_check) if row else (0, None, None)


def claim_due():
    """Claim a due interval once, even if two workers poll simultaneously."""
    now = utc_now()
    with operations.SessionLocal.begin() as session:
        session.execute(update(CollectionSchedule).where(
            CollectionSchedule.id == 1
        ).values(last_check=now))
        row = session.get(CollectionSchedule, 1)
        if not row or not row.hours or not row.next_due or row.next_due > now:
            return None
        start = row.next_due - timedelta(hours=row.hours)
        row.next_due = now + timedelta(hours=row.hours)
        return start


def recent_runs(limit=100):
    stmt = select(CollectionRun.__table__).order_by(CollectionRun.id.desc()).limit(limit)
    with operations.SessionLocal() as session:
        return [dict(row) for row in session.execute(stmt).mappings()]


def store_results(query, limit, ids, papers, run_id=None):
    """Store the papers, links, search and final counts in one transaction."""
    with operations.SessionLocal.begin() as session:
        # Serialize SQLite writers before checking for duplicate PMIDs.
        if session.get_bind().dialect.name == "sqlite":
            session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        unique = {str(p["pmid"]): p for p in papers}
        existing = set(session.scalars(select(Publication.pmid).where(
            Publication.pmid.in_(list(unique))
        )))
        session.add_all(Publication(**p) for key, p in unique.items() if key not in existing)
        history = SearchHistory(
            query=query, max_results=limit, results_count=len(unique),
            new_publications=len(unique) - len(existing), duplicates_skipped=len(existing),
        )
        session.add(history)
        session.flush()
        session.add_all(SearchPublication(search_id=history.id, pmid=key) for key in unique)
        if run_id is None:
            return history.id
        run = session.get(CollectionRun, run_id)
        run.retrieved = history.results_count
        run.skipped = history.duplicates_skipped
        run.added = history.new_publications
        run.search_id = history.id
        run.finished = utc_now()
        run.status = "Success" if set(map(str, ids)) == set(unique) else "Partial"
        run.detail = (f"Search #{history.id} · {run.retrieved} retrieved · "
                      f"{run.added} new · {run.skipped} already stored")
        if run.status == "Partial":
            run.detail += " · Some requested records were missing"
        return run.status, run.detail


def collect(topic, mode="Manual", since=None):
    query, limit = topic["query"], topic["max_results"]
    now = utc_now()
    if since is not None:
        query = f'({query}) AND ("{since:%Y/%m/%d}"[EDAT] : "{now:%Y/%m/%d}"[EDAT])'
    with operations.SessionLocal.begin() as session:
        run = CollectionRun(topic=topic["name"], query=query, mode=mode,
                            started=now, status="Running")
        session.add(run)
        session.flush()
        run_id = run.id

    stage = "PubMed retrieval"
    try:
        if settings.DEMO_MODE:
            from demo import search_records
            ids, papers = search_records(query, limit)
        else:
            ids = pubmed.search_pubmed(query=query, max_results=limit)
            papers = pubmed.fetch_pubmed_details(ids) if ids else []
        if papers:
            stage = "Database storage"
            return store_results(query, limit, ids, papers, run_id)
        status, detail = ("Failed", "No record details returned") if ids else ("Empty", "No matches")
    except Exception as error:
        logging.getLogger("biosearch.collection").warning("%s: %s", stage, type(error).__name__)
        # Never persist API URLs, credentials, or raw exception text.
        status, detail = "Failed", f"{stage} failed ({type(error).__name__})"

    with operations.SessionLocal.begin() as session:
        run = session.get(CollectionRun, run_id)
        run.status, run.detail, run.finished = status, detail, utc_now()
    return status, detail

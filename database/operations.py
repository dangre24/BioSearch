from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from database.connection import SessionLocal
from database.models import (
    Publication,
    SearchHistory,
    SearchPublication,
    ResearchTopic
)


def save_publications(publications: list[dict]) -> dict:
    """Store publications while preventing duplicates."""

    inserted = 0
    skipped = 0

    with SessionLocal() as session:

        for publication in publications:

            existing = session.get(
                Publication,
                publication["pmid"]
            )

            if existing is not None:
                skipped += 1
                continue

            new_publication = Publication(
                **publication
            )

            session.add(new_publication)
            inserted += 1

        session.commit()

    return {
        "inserted": inserted,
        "skipped": skipped
    }


def count_publications() -> int:
    """Return the total number of stored publications."""

    with SessionLocal() as session:

        statement = select(
            func.count()
        ).select_from(Publication)

        return session.scalar(statement) or 0


def save_search_history(
    query: str,
    max_results: int,
    results_count: int,
    new_publications: int,
    duplicates_skipped: int,
    pmids: list[str] | None = None
) -> int:
    """Record a search and associate its publications."""

    with SessionLocal() as session:

        search = SearchHistory(
            query=query,
            max_results=max_results,
            results_count=results_count,
            new_publications=new_publications,
            duplicates_skipped=duplicates_skipped
        )

        session.add(search)
        session.flush()

        search_id = search.id

        for pmid in dict.fromkeys(pmids or []):

            association = SearchPublication(
                search_id=search_id,
                pmid=pmid
            )

            session.add(association)

        session.commit()

        return search_id



def repair_missing_years() -> dict:
    """Retrieve and repair missing publication years."""

    from services.pubmed import fetch_pubmed_details

    with SessionLocal() as session:

        statement = select(Publication.pmid).where(
            (Publication.year == "") |
            (Publication.year.is_(None))
        )

        pmids = list(session.scalars(statement))

    if not pmids:
        return {"checked": 0, "updated": 0}

    publications = fetch_pubmed_details(pmids)

    updated = 0

    with SessionLocal() as session:

        for publication in publications:

            existing = session.get(
                Publication,
                publication["pmid"]
            )

            if (
                existing is not None
                and not existing.year
                and publication["year"]
            ):
                existing.year = publication["year"]
                updated += 1

        session.commit()

    return {
        "checked": len(pmids),
        "updated": updated
    }

def get_all_publications() -> list[dict]:
    """Retrieve all publications from the database."""

    with SessionLocal() as session:

        publications = session.query(Publication).all()

        return [
            {
                "pmid": p.pmid,
                "title": p.title,
                "authors": p.authors,
                "journal": p.journal,
                "year": p.year,
                "abstract": p.abstract,
                "doi": p.doi,
                "url": p.url,
                "source": p.source,
                "retrieved_at": p.retrieved_at
            }
            for p in publications
        ]
# 1. Append this function to database/operations.py.


def get_search_history() -> list[dict]:
    """Return saved searches, newest first, including repeated queries."""
    statement = select(SearchHistory).order_by(
        SearchHistory.searched_at.desc(), SearchHistory.id.desc()
    )
    with SessionLocal() as session:
        return [
            {
                "id": row.id,
                "searched_at": row.searched_at,
                "query": row.query,
                "source": row.source,
                "max_results": row.max_results,
                "results_count": row.results_count,
                "new_publications": row.new_publications,
                "duplicates_skipped": row.duplicates_skipped,
            }
            for row in session.scalars(statement)
        ]
def get_search_publications(search_id: int) -> list[dict]:
    """Return the saved papers linked to one search."""

    statement = (
        select(Publication.__table__)
        .join(
            SearchPublication,
            Publication.pmid == SearchPublication.pmid
        )
        .where(SearchPublication.search_id == search_id)
        .order_by(Publication.title, Publication.pmid)
    )

    with SessionLocal() as session:
        return [
            dict(row)
            for row in session.execute(statement).mappings()
        ]



def _validate_topic(name, query, max_results):
    name, query = name.strip(), query.strip()
    if not name or len(name) > 100:
        raise ValueError("Use a topic name of 1 to 100 characters.")
    if not query:
        raise ValueError("Enter a PubMed query.")
    if type(max_results) is not int or not 1 <= max_results <= 100:
        raise ValueError("Choose a result limit from 1 to 100.")
    return name, query


def save_topic(name: str, query: str, max_results: int = 20) -> int:
    """Save a topic without contacting PubMed."""
    name, query = _validate_topic(name, query, max_results)
    with SessionLocal() as session:
        topic = ResearchTopic(name=name, query=query, max_results=max_results)
        session.add(topic)
        try:
            session.flush()
            topic_id = topic.id
            session.commit()
        except IntegrityError as error:
            session.rollback()
            if session.scalar(select(ResearchTopic.id).where(ResearchTopic.name == name)):
                raise ValueError("That topic name is already in use.") from error
            raise
        return topic_id


def get_topics() -> list[dict]:
    """List saved topics alphabetically."""
    statement = select(ResearchTopic.__table__).order_by(ResearchTopic.name)
    with SessionLocal() as session:
        return [dict(row) for row in session.execute(statement).mappings()]


def update_topic(topic_id, name, query, max_results):
    """Edit the saved query without changing previous searches."""
    name, query = _validate_topic(name, query, max_results)
    with SessionLocal() as session:
        topic = session.get(ResearchTopic, topic_id)
        if topic is None:
            raise ValueError("Topic no longer exists.")
        topic.name, topic.query, topic.max_results = name, query, max_results
        try:
            session.commit()
        except IntegrityError as error:
            session.rollback()
            if session.scalar(select(ResearchTopic.id).where(ResearchTopic.name == name)):
                raise ValueError("That topic name is already in use.") from error
            raise


def delete_topic(topic_id):
    """Remove only the saved topic."""
    with SessionLocal() as session:
        topic = session.get(ResearchTopic, topic_id)
        if topic is None:
            raise ValueError("Topic no longer exists.")
        session.delete(topic)
        session.commit()

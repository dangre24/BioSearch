
import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.connection import Base
from database import operations
from database.models import Publication, SearchHistory, SearchPublication


@pytest.fixture
def test_db(monkeypatch):

    engine = create_engine("sqlite:///:memory:")

    Base.metadata.create_all(engine)

    TestSession = sessionmaker(bind=engine)

    monkeypatch.setattr(
        operations,
        "SessionLocal",
        TestSession
    )

    yield TestSession

    engine.dispose()


def test_empty_database(test_db):

    assert operations.count_publications() == 0


def test_save_publication(test_db):

    publications = [
        {
            "pmid": "123456",
            "title": "Example research paper",
            "year": "2024"
        }
    ]

    result = operations.save_publications(publications)

    assert result["inserted"] == 1
    assert result["skipped"] == 0
    assert operations.count_publications() == 1


def test_duplicate_prevention(test_db):

    publications = [
        {
            "pmid": "123456",
            "title": "Example research paper",
            "year": "2024"
        }
    ]

    operations.save_publications(publications)

    result = operations.save_publications(publications)

    assert result["inserted"] == 0
    assert result["skipped"] == 1
    assert operations.count_publications() == 1


def test_multiple_publications(test_db):

    publications = [
        {"pmid": "111", "title": "Paper One"},
        {"pmid": "222", "title": "Paper Two"},
        {"pmid": "333", "title": "Paper Three"}
    ]

    result = operations.save_publications(publications)

    assert result["inserted"] == 3
    assert operations.count_publications() == 3


def test_search_history(test_db):

    operations.save_search_history(
        query="BRCA1 breast cancer",
        max_results=20,
        results_count=20,
        new_publications=15,
        duplicates_skipped=5
    )

    with test_db() as session:

        history = session.query(SearchHistory).first()

        assert history is not None
        assert history.query == "BRCA1 breast cancer"
        assert history.max_results == 20
        assert history.results_count == 20
        assert history.new_publications == 15
        assert history.duplicates_skipped == 5


def test_repeated_search_history(test_db):

    for _ in range(2):

        operations.save_search_history(
            query="DNA methylation",
            max_results=20,
            results_count=20,
            new_publications=0,
            duplicates_skipped=20
        )

    with test_db() as session:

        assert session.query(SearchHistory).count() == 2


def test_repair_missing_year(test_db, monkeypatch):

    operations.save_publications([
        {
            "pmid": "123456",
            "title": "Example publication",
            "year": ""
        }
    ])

    def mock_fetch(pmids):

        assert pmids == ["123456"]

        return [
            {
                "pmid": "123456",
                "year": "2024"
            }
        ]

    monkeypatch.setattr(
        "services.pubmed.fetch_pubmed_details",
        mock_fetch
    )

    result = operations.repair_missing_years()

    assert result["checked"] == 1
    assert result["updated"] == 1

    with test_db() as session:

        publication = session.get(
            Publication,
            "123456"
        )

        assert publication.year == "2024"


def test_no_missing_years(test_db, monkeypatch):

    operations.save_publications([
        {
            "pmid": "123456",
            "title": "Complete publication",
            "year": "2024"
        }
    ])

    def mock_fetch(pmids):
        pytest.fail("Unnecessary PubMed request")

    monkeypatch.setattr(
        "services.pubmed.fetch_pubmed_details",
        mock_fetch
    )

    result = operations.repair_missing_years()

    assert result["checked"] == 0
    assert result["updated"] == 0

def test_search_publication_relationship(test_db):

    operations.save_publications([
        {"pmid": "111", "title": "Paper One"},
        {"pmid": "222", "title": "Paper Two"}
    ])

    search_id = operations.save_search_history(
        query="DNA methylation",
        max_results=20,
        results_count=2,
        new_publications=2,
        duplicates_skipped=0,
        pmids=["111", "222"]
    )

    with test_db() as session:

        links = session.query(SearchPublication).filter_by(
            search_id=search_id
        ).all()

        assert len(links) == 2
        assert {link.pmid for link in links} == {"111", "222"}

def test_duplicate_search_associations(test_db):

    operations.save_publications([
        {"pmid": "111", "title": "Paper One"}
    ])

    search_id = operations.save_search_history(
        query="BRCA1",
        max_results=20,
        results_count=1,
        new_publications=1,
        duplicates_skipped=0,
        pmids=["111", "111"]
    )

    with test_db() as session:

        links = session.query(SearchPublication).filter_by(
            search_id=search_id
        ).all()

        assert len(links) == 1

def test_publication_in_multiple_searches(test_db):

    operations.save_publications([
        {"pmid": "111", "title": "Shared Publication"}
    ])

    search_ids = []

    for query in ["BRCA1", "Breast cancer"]:

        search_id = operations.save_search_history(
            query=query,
            max_results=20,
            results_count=1,
            new_publications=0,
            duplicates_skipped=1,
            pmids=["111"]
        )

        search_ids.append(search_id)

    with test_db() as session:

        links = session.query(SearchPublication).filter_by(
            pmid="111"
        ).all()

        assert len(links) == 2
        assert {link.search_id for link in links} == set(search_ids)
        assert operations.count_publications() == 1
# 2. Append these tests to tests/test_database.py.


def test_history_starts_empty(test_db):
    assert operations.get_search_history() == []


def test_history_keeps_repeated_queries(test_db):
    first = operations.save_search_history("BRCA1", 10, 3, 3, 0)
    second = operations.save_search_history("BRCA1", 10, 3, 0, 3)
    rows = operations.get_search_history()
    assert [row["id"] for row in rows] == [second, first]
    assert rows[0]["query"] == "BRCA1"
    assert rows[0]["duplicates_skipped"] == 3
    assert rows[1]["new_publications"] == 3


def test_unknown_search_returns_no_papers(test_db):
    assert operations.get_search_publications(999) == []


def test_repeated_query_keeps_distinct_paper_sets(test_db):
    operations.save_publications([
        {"pmid": "1", "title": "Shared paper"},
        {"pmid": "2", "title": "First only"},
        {"pmid": "3", "title": "Second only"},
    ])
    first = operations.save_search_history("BRCA1", 2, 2, 2, 0, ["1", "2"])
    second = operations.save_search_history("BRCA1", 2, 2, 1, 1, ["1", "3"])
    assert [p["pmid"] for p in operations.get_search_publications(first)] == ["2", "1"]
    assert [p["pmid"] for p in operations.get_search_publications(second)] == ["3", "1"]


def test_topics_start_empty(test_db):
    assert operations.get_topics() == []


def test_topic_round_trip(test_db):
    topic_id = operations.save_topic("  Genetics  ", " BRCA1 AND breast cancer ")
    operations.save_topic("Aging", "aging", 5)
    rows = operations.get_topics()
    assert [row["name"] for row in rows] == ["Aging", "Genetics"]
    assert rows[1]["id"] == topic_id
    assert rows[1]["query"] == "BRCA1 AND breast cancer"
    assert rows[1]["max_results"] == 20
    assert rows[0]["max_results"] == 5
    assert operations.get_search_history() == []


def test_duplicate_topic_keeps_original(test_db):
    operations.save_topic("Genetics", "BRCA1")
    with pytest.raises(ValueError, match="already in use"):
        operations.save_topic(" Genetics ", "TP53")
    assert [row["query"] for row in operations.get_topics()] == ["BRCA1"]


@pytest.mark.parametrize("name, query, limit", [
    (" ", "BRCA1", 20),
    ("A" * 101, "BRCA1", 20),
    ("Genetics", " ", 20),
    ("Genetics", "BRCA1", 0),
    ("Genetics", "BRCA1", 101),
])
def test_invalid_topic(test_db, name, query, limit):
    with pytest.raises(ValueError):
        operations.save_topic(name, query, limit)
    assert operations.get_topics() == []

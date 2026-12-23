"""Use temporary SQLite storage and simulated PubMed responses only."""

from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import collect_topics as runner
from database import connection, operations


@pytest.fixture
def search(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'collection.db'}")
    monkeypatch.setattr(connection, "engine", engine)
    monkeypatch.setattr(operations, "SessionLocal", sessionmaker(bind=engine))
    connection.init_db()
    mock = Mock(return_value=["123"])
    monkeypatch.setattr(runner.pubmed, "search_pubmed", mock)
    monkeypatch.setattr(runner.pubmed, "fetch_pubmed_details",
                        lambda ids: [{"pmid": "123", "title": "Sample"}])
    yield mock
    engine.dispose()


def test_no_topics(search):
    assert runner.main() == 0
    search.assert_not_called()


def test_repeated_pass(search):
    operations.save_topic("Example", "BRCA1", 15)
    assert runner.main() == 0
    search.assert_called_once_with(query="BRCA1", max_results=15)
    assert runner.main() == 0
    assert operations.count_publications() == 1
    history = operations.get_search_history()
    assert len(history) == 2
    assert history[0]["duplicates_skipped"] == 1


def test_timeout_does_not_stop_next_topic(search, capsys):
    operations.save_topic("A", "first")
    operations.save_topic("B", "second")
    search.side_effect = [TimeoutError("private detail"), ["123"]]
    assert runner.main() == 1
    assert "private detail" not in capsys.readouterr().out
    assert operations.get_search_history()[0]["query"] == "second"


def test_no_matches(search):
    operations.save_topic("Example", "test")
    search.return_value = []
    assert runner.main() == 0
    assert operations.get_search_history() == []


def test_partial_fetch(search):
    operations.save_topic("Example", "test")
    search.return_value = ["123", "456"]
    assert runner.main() == 1
    assert operations.count_publications() == 1
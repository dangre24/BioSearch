"""Exercise the Saved Topics form against a disposable SQLite database."""

from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from streamlit.testing.v1 import AppTest

from database import connection, operations


@pytest.fixture
def topics_page(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'topics.db'}")
    monkeypatch.setattr(connection, "engine", engine)
    monkeypatch.setattr(operations, "SessionLocal", sessionmaker(bind=engine))
    try:
        app = Path(__file__).resolve().parents[1] / "app.py"
        page = AppTest.from_file(str(app), default_timeout=10).run()
        page.sidebar.radio[0].set_value("Saved Topics").run()
        assert not page.exception
        yield page
    finally:
        engine.dispose()


def submit(page, name, query):
    page.text_input[0].set_value(name)
    page.text_area[0].set_value(query)
    next(b for b in page.button if b.label == "Save Topic").click().run()
    assert not page.exception


def test_topic_survives_navigation(topics_page):
    page = topics_page
    assert page.info
    page.number_input[0].set_value(15)
    submit(page, "Genetics", "BRCA1 AND breast cancer")
    assert page.success
    page.sidebar.radio[0].set_value("Research Search").run()
    page.sidebar.radio[0].set_value("Saved Topics").run()
    assert page.code[0].value == "BRCA1 AND breast cancer"
    assert operations.get_topics()[0]["max_results"] == 15
    assert operations.get_search_history() == []


def test_duplicate_topic_preserves_query(topics_page):
    submit(topics_page, "Genetics", "BRCA1")
    submit(topics_page, "Genetics", "TP53")
    assert topics_page.warning
    assert [item.value for item in topics_page.code] == ["BRCA1"]


def test_blank_query_shows_warning(topics_page):
    submit(topics_page, "Genetics", "  ")
    assert topics_page.warning
    assert operations.get_topics() == []



def run_saved(page):
    next(b for b in page.button if b.label == "Run Search").click().run()
    assert not page.exception


def test_saved_search_repeat(topics_page, monkeypatch):
    from unittest.mock import Mock
    search = Mock(return_value=["123"])
    monkeypatch.setattr("services.pubmed.search_pubmed", search)
    monkeypatch.setattr("services.pubmed.fetch_pubmed_details",
                        lambda ids: [{"pmid": ids[0], "title": "Sample paper"}])
    topics_page.number_input[0].set_value(15)
    submit(topics_page, "Genetics", "BRCA1")
    search.assert_not_called()
    run_saved(topics_page)
    search.assert_called_once_with(query="BRCA1", max_results=15)
    assert topics_page.success
    run_saved(topics_page)
    history = operations.get_search_history()
    assert len(history) == 2
    assert operations.count_publications() == 1
    assert history[0]["duplicates_skipped"] == 1
    for row in history:
        assert [p["pmid"] for p in operations.get_search_publications(row["id"])] == ["123"]


def test_saved_search_empty(topics_page, monkeypatch):
    monkeypatch.setattr("services.pubmed.search_pubmed", lambda **kwargs: [])
    submit(topics_page, "Genetics", "BRCA1")
    run_saved(topics_page)
    assert topics_page.info
    assert operations.get_search_history() == []


def test_saved_search_timeout(topics_page, monkeypatch):
    from unittest.mock import Mock
    monkeypatch.setattr("services.pubmed.search_pubmed", Mock(side_effect=TimeoutError))
    submit(topics_page, "Genetics", "BRCA1")
    run_saved(topics_page)
    assert topics_page.error
    assert operations.get_search_history() == []
    assert operations.count_publications() == 0



def test_edit_topic_card(topics_page):
    page = topics_page
    submit(page, "Genetics", "BRAC1")
    page.text_area[1].set_value("BRCA1")
    next(b for b in page.button if b.label == "Save changes").click().run()
    assert not page.exception
    assert page.code[0].value == "BRCA1"


def test_delete_requires_name_and_keeps_history(topics_page):
    page = topics_page
    submit(page, "Genetics", "BRCA1")
    operations.save_publications([{"pmid": "100", "title": "Example"}])
    sid = operations.save_search_history("BRCA1", 20, 1, 1, 0, ["100"])
    next(b for b in page.button if b.label == "Delete topic").click().run()
    assert page.warning and len(operations.get_topics()) == 1
    page.text_input[-1].set_value("Genetics")
    next(b for b in page.button if b.label == "Delete topic").click().run()
    assert not page.exception and operations.get_topics() == []
    assert operations.get_search_history()[0]["id"] == sid
    assert operations.get_search_publications(sid)[0]["pmid"] == "100"


def test_duplicate_rename(topics_page):
    topic_id = operations.save_topic("First", "A")
    operations.save_topic("Second", "B")
    with pytest.raises(ValueError, match="already in use"):
        operations.update_topic(topic_id, "Second", "C", 10)
    assert operations.get_topics()[0]["query"] == "A"

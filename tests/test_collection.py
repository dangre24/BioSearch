"""No live requests, clocks, or persistent research data."""

from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from streamlit.testing.v1 import AppTest

import collect_topics
from database import connection, operations
from services import collection as service


@pytest.fixture
def clock(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setattr(connection, "engine", engine)
    monkeypatch.setattr(operations, "SessionLocal", sessionmaker(bind=engine))
    connection.init_db()
    now = Mock(return_value=datetime(2026, 12, 23, 12))
    monkeypatch.setattr(service, "utc_now", now)
    monkeypatch.setattr(service.pubmed, "search_pubmed", Mock(return_value=["1"]))
    monkeypatch.setattr(service.pubmed, "fetch_pubmed_details",
                        Mock(return_value=[{"pmid": "1", "title": "Test"}]))
    operations.save_topic("Test", "A OR B", 10)
    yield now
    engine.dispose()


@pytest.mark.parametrize("hours", [1, 24, 168])
def test_due_once_and_pause(clock, hours):
    assert service.claim_due() is None
    service.configure(hours)
    assert service.claim_due() is None
    clock.return_value += timedelta(hours=hours)
    assert collect_topics.main(due=True) == 0
    assert collect_topics.main(due=True) == 0
    service.pubmed.search_pubmed.assert_called_once()
    assert service.recent_runs()[0]["mode"] == "Scheduled"
    service.configure(0)
    clock.return_value += timedelta(days=9)
    assert service.claim_due() is None


def test_catch_up_and_dedup(clock):
    service.configure(24)
    clock.return_value += timedelta(days=3)
    collect_topics.main(due=True)
    row = service.recent_runs()[0]
    assert row["query"] == '(A OR B) AND ("2026/12/23"[EDAT] : "2026/12/26"[EDAT])'
    assert row["added"] == 1
    collect_topics.main()
    assert service.recent_runs()[0]["skipped"] == 1
    assert len(operations.get_search_history()) == 2


def test_empty_and_failure_logs(clock):
    service.pubmed.search_pubmed.side_effect = [[], TimeoutError("secret")]
    assert collect_topics.main() == 0
    assert collect_topics.main() == 1
    rows = service.recent_runs()
    assert [r["status"] for r in rows] == ["Failed", "Empty"]
    assert "secret" not in rows[0]["detail"]


def test_storage_rollback(clock, monkeypatch):
    monkeypatch.setattr(service, "SearchPublication", Mock(side_effect=RuntimeError))
    assert collect_topics.main() == 1
    assert operations.count_publications() == 0
    assert operations.get_search_history() == []
    assert service.recent_runs()[0]["status"] == "Failed"


def test_monitor(clock):
    page = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                             default_timeout=10).run()
    page.sidebar.radio[0].set_value("Collection Monitor").run()
    assert page.selectbox[0].value == "Off"
    page.selectbox[0].select("Daily")
    page.button[0].click().run()
    assert service.schedule()[0] == 24
    assert page.warning
    clock.return_value += timedelta(days=1)
    collect_topics.main(due=True)
    page.button[1].click().run()
    assert not page.exception
    assert page.dataframe[0].value.iloc[0]["status"] == "Success"
    assert not page.warning

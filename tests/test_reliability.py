"""Offline checks at the HTTP, persistence and UI boundaries."""
from unittest.mock import Mock

import pytest
import requests
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from streamlit.testing.v1 import AppTest

from database import connection, operations
from services import collection, http_client as client, pubmed, settings, uniprot


def response(status=200):
    r = requests.Response()
    r.status_code = status
    r._content = b'{"results":[]}'
    return r


@pytest.fixture
def offline(monkeypatch):
    monkeypatch.setattr(settings, "ATTEMPTS", 3)
    monkeypatch.setattr(client, "_next", {})
    monkeypatch.setattr(client, "time", Mock(wraps=client.time, sleep=Mock()))
    monkeypatch.setattr(pubmed.Entrez, "email", "test@example.org")
    monkeypatch.setattr(pubmed.Entrez, "api_key", "private-key")
    monkeypatch.setattr(requests, "post", Mock())
    monkeypatch.setattr(requests, "get", Mock())


@pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
def test_retry_then_success(offline, status):
    error = response(status)
    error.headers["Retry-After"] = "3"
    requests.get.side_effect = [error, response()]
    assert uniprot.search_uniprot("example") == []
    assert requests.get.call_count == 2
    assert requests.get.call_args.kwargs["timeout"] == (5, settings.TIMEOUT)
    client.time.sleep.assert_any_call(3)


def test_long_cooldown(offline):
    r = response(429)
    r.headers["Retry-After"] = "120"
    requests.get.return_value = r
    for _ in range(2):
        with pytest.raises(client.ServiceError):
            uniprot.search_uniprot("example")
    assert requests.get.call_count == 1


def test_timeout_is_bounded_and_redacted(offline, caplog):
    requests.post.side_effect = requests.Timeout("private-key")
    with pytest.raises(client.ServiceError) as error:
        pubmed.search_pubmed("sensitive_query")
    assert requests.post.call_count == 3
    assert requests.post.call_args.kwargs["timeout"] == (5, settings.TIMEOUT)
    for secret in ("private-key", "sensitive_query"):
        assert secret not in str(error.value) + caplog.text


def test_bad_query_not_retried(offline):
    requests.get.return_value = response(400)
    with pytest.raises(client.ServiceError):
        uniprot.search_uniprot("example")
    assert requests.get.call_count == 1


def test_bad_payloads(offline):
    requests.post.return_value = response()
    requests.get.return_value = response()
    requests.get.return_value._content = b"{}"
    with pytest.raises(client.ServiceError):
        pubmed.search_pubmed("test")
    with pytest.raises(client.ServiceError):
        pubmed.fetch_pubmed_details(["42"])
    with pytest.raises(client.ServiceError):
        uniprot.search_uniprot("test")


def test_xml_metadata_and_inline_markup(offline):
    r = response()
    r._content = b"""<PubmedArticleSet><PubmedArticle><MedlineCitation>
    <PMID>42</PMID><Article><ArticleTitle>A <i>gene</i> study</ArticleTitle>
    <AuthorList><Author><CollectiveName>Group</CollectiveName></Author></AuthorList>
    <Journal><Title>Science</Title><JournalIssue><PubDate>
    <MedlineDate>2020 Spring</MedlineDate></PubDate></JournalIssue></Journal>
    <Abstract><AbstractText>One</AbstractText><AbstractText>Two</AbstractText></Abstract>
    </Article></MedlineCitation><PubmedData><ArticleIdList>
    <ArticleId IdType="doi">10.1/x</ArticleId></ArticleIdList></PubmedData>
    </PubmedArticle></PubmedArticleSet>"""
    requests.post.return_value = r
    paper, = pubmed.fetch_pubmed_details(["42"])
    assert paper["title"] == "A gene study"
    assert paper["authors"] == "Group"
    assert paper["abstract"] == "One Two"
    assert paper["year"] == "2020" and paper["doi"] == "10.1/x"
    assert "private-key" not in requests.post.call_args.args[0]


@pytest.mark.parametrize("limit", [-1, 101, True, 1.5])
def test_invalid_limits(offline, limit):
    for search in (pubmed.search_pubmed, uniprot.search_uniprot):
        with pytest.raises(ValueError):
            search("example", limit)
    requests.post.assert_not_called()
    requests.get.assert_not_called()


def test_setting_bounds(monkeypatch):
    monkeypatch.setenv("BIOSEARCH_ATTEMPTS", "99")
    with pytest.raises(ValueError):
        settings.integer("BIOSEARCH_ATTEMPTS", 3, 1, 5)


def test_interactive_write_is_atomic(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'results.db'}")
    monkeypatch.setattr(operations, "SessionLocal", sessionmaker(bind=engine))
    connection.Base.metadata.create_all(engine)
    monkeypatch.setattr(collection, "SearchPublication", Mock(side_effect=RuntimeError))
    with pytest.raises(RuntimeError):
        collection.store_results("example", 10, ["42"], [{"pmid": "42", "title": "Paper"}])
    assert operations.count_publications() == 0
    assert operations.get_search_history() == []
    engine.dispose()


def test_lookup_cache(offline, monkeypatch):
    monkeypatch.setattr(connection, "init_db", lambda: None)
    monkeypatch.setattr(operations, "count_publications", lambda: 0)
    monkeypatch.setattr(settings, "CACHE_SECONDS", 300)
    requests.get.return_value = response()
    page = AppTest.from_file(str(settings.ROOT / "app.py"), default_timeout=10).run()
    page.sidebar.radio[0].set_value("Protein Explorer").run()
    page.text_input[0].set_value("cache-test")
    for _ in range(2):
        page.button[0].click().run()
        assert not page.exception
    assert requests.get.call_count == 1


def test_pubmed_pacing(offline):
    client.time.monotonic.return_value = 10
    client._pace("PubMed")
    client._pace("PubMed")
    client.time.sleep.assert_called_once_with(pytest.approx(0.7))


def test_explicit_http_date(offline):
    client.time.time.return_value = 0
    assert client._retry_after("Thu, 01 Jan 1970 00:00:05 GMT") == 5


def test_sqlite_settings(tmp_path, monkeypatch):
    # Inspect an isolated engine, without opening the user's configured database.
    import runpy
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    engine = runpy.run_path(str(settings.ROOT / "database" / "connection.py"))["engine"]
    with engine.connect() as db:
        assert db.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
        assert db.exec_driver_sql("PRAGMA busy_timeout").scalar() == settings.DB_WAIT * 1000
    engine.dispose()


def test_two_writers_share_one_paper(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    engine = create_engine(f"sqlite:///{tmp_path / 'writers.db'}")
    monkeypatch.setattr(operations, "SessionLocal", sessionmaker(bind=engine))
    connection.Base.metadata.create_all(engine)
    with ThreadPoolExecutor(max_workers=2) as pool:
        ids = list(pool.map(lambda q: collection.store_results(
            q, 10, ["42"], [{"pmid": "42", "title": "Paper"}]
        ), ["first", "second"]))
    assert len(set(ids)) == 2
    assert operations.count_publications() == 1
    assert sum(r["new_publications"] for r in operations.get_search_history()) == 1
    engine.dispose()

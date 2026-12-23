"""Exercise the custom protein page without network calls or stored publications."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from database import connection, operations


APP = Path(__file__).resolve().parents[1] / "app.py"


@pytest.fixture
def page(monkeypatch):
    # The opening Research Search page normally initializes and reads SQLite.
    monkeypatch.setattr(connection, "init_db", lambda: None)
    monkeypatch.setattr(operations, "count_publications", lambda: 0)
    app = AppTest.from_file(str(APP), default_timeout=10).run()
    assert not app.exception
    app.sidebar.radio[0].set_value("Custom Sequence Analysis").run()
    assert not app.exception
    return app


def analyze(page):
    button = next(b for b in page.button if b.label == "Analyze Sequence")
    button.click().run()
    assert not page.exception, [error.message for error in page.exception]


def test_manual_sequence(page):
    page.text_area[0].set_value("ac d\ne").run()
    analyze(page)
    metrics = {m.label: m.value for m in page.metric}
    assert metrics["Sequence Length"] == "4 aa"
    assert page.session_state["custom_protein"]["sequence"] == "ACDE"


def test_fasta_upload(page):
    page.radio[0].set_value("Upload FASTA").run()
    data = b">example Example protein\nMKWVTFISL\nLFLFSSAYS\n"
    page.file_uploader[0].set_value(("example.fasta", data, "text/plain")).run()
    analyze(page)
    assert page.session_state["custom_protein"]["protein_name"] == "Example protein"
    assert any(m.label == "Sequence Length" and m.value == "18 aa" for m in page.metric)


def test_multiple_records_show_warning(page):
    page.radio[0].set_value("Upload FASTA").run()
    data = b">first\nAC\n>second\nDE"
    page.file_uploader[0].set_value(("two.fa", data, "text/plain")).run()
    analyze(page)
    assert any("exactly one FASTA record" in w.value for w in page.warning)
    assert not page.metric


def test_changing_input_clears_previous_result(page):
    page.text_area[0].set_value("ACDE").run()
    analyze(page)
    assert page.metric
    page.text_area[0].set_value("ACDX").run()
    assert not page.metric
    assert "custom_protein" not in page.session_state
    analyze(page)
    assert any("Invalid amino acids: X" in w.value for w in page.warning)
    assert not page.metric


def test_chart_selection_preserves_results(page):
    page.text_area[0].set_value("AACE").run()
    analyze(page)
    page.radio(key="composition_custom").set_value("Percentage (%)").run()
    assert not page.exception
    assert page.radio(key="composition_custom").value == "Percentage (%)"
    table = page.dataframe[0].value.set_index("Amino acid")
    assert len(table) == 20
    assert table.loc["A", "Count"] == 2
    assert table.loc["A", "Percentage (%)"] == 50



def test_failed_search_clears_results(page, monkeypatch):

    def fail_search(**kwargs):
        raise TimeoutError("Simulated timeout")

    monkeypatch.setattr(
        "services.pubmed.search_pubmed",
        fail_search
    )

    page.sidebar.radio[0].set_value(
        "Research Search"
    ).run()

    page.session_state["publications"] = [
        {
            "pmid": "123",
            "title": "Old paper",
            "year": "2024",
            "journal": "Test"
        }
    ]

    page.text_input[0].set_value("new topic").run()

    assert any(
        h.value == "Research Results"
        for h in page.header
    )

    page.button[0].click().run()

    assert not page.exception
    assert page.error
    assert not page.session_state.get("publications")

    assert all(
        h.value != "Research Results"
        for h in page.header
    )


def test_empty_library(page, monkeypatch):
    monkeypatch.setattr(operations, "get_all_publications", lambda: [])
    page.sidebar.radio[0].set_value("Database").run()
    assert not page.exception
    assert "first publications" in page.info[0].value


def test_library_filters_and_sorting(page, monkeypatch):
    records = [
        dict(pmid="1", title="<i>Alpha</i>", abstract="A+B", authors="Lee", journal=" One ", year="2020"),
        dict(pmid="2", title="Beta", abstract=None, authors=None, journal="Two", year="2024"),
        dict(pmid="3", title="Gamma", abstract=None, authors="Lee", journal=None, year=None),
    ]
    monkeypatch.setattr(operations, "get_all_publications", lambda: records)
    page.sidebar.radio[0].set_value("Database").run()
    assert [e.label for e in page.expander] == ["Beta", "Alpha", "Gamma"]
    page.selectbox[0].select("Oldest first")
    next(b for b in page.button if b.label == "Search Database").click().run()
    assert [e.label for e in page.expander] == ["Alpha", "Beta", "Gamma"]
    page.text_input(key="library_keyword").set_value("a+b")
    next(b for b in page.button if b.label == "Search Database").click().run()
    assert [e.label for e in page.expander] == ["Alpha"]
    page.text_input(key="library_keyword").set_value("")
    next(b for b in page.button if b.label == "Search Database").click().run()
    page.text_input(key="library_author").set_value("lee")
    next(b for b in page.button if b.label == "Search Database").click().run()
    assert len(page.expander) == 2
    page.multiselect(key="library_journals").select("One")
    next(b for b in page.button if b.label == "Search Database").click().run()
    assert [e.label for e in page.expander] == ["Alpha"]
    page.multiselect(key="library_years").select("2024")
    next(b for b in page.button if b.label == "Search Database").click().run()
    assert not page.exception
    assert not page.expander
    assert "No matches" in page.info[0].value

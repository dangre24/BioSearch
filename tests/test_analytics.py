
import pandas as pd
import pytest

from services.analytics import (
    publications_by_year,
    top_journals,
    top_authors,
    database_statistics
)


@pytest.fixture
def sample_data():

    return pd.DataFrame({
        "year": ["2024", "2024", "2025"],
        "journal": ["Nature", "Nature", "Cells"],
        "authors": [
            "Author A; Author B",
            "Author A",
            "Author C"
        ],
        "abstract": ["Abstract 1", "", "Abstract 3"]
    })


def test_publications_by_year(sample_data):

    results = publications_by_year(sample_data)

    assert results[2024] == 2
    assert results[2025] == 1


def test_top_journals(sample_data):

    results = top_journals(sample_data)

    assert results["Nature"] == 2


def test_top_authors(sample_data):

    results = top_authors(sample_data)

    assert results["Author A"] == 2


def test_database_statistics(sample_data):

    stats = database_statistics(sample_data)

    assert stats["total_publications"] == 3
    assert stats["unique_journals"] == 2
    assert stats["unique_authors"] == 3
    assert stats["publications_with_abstracts"] == 2


def test_missing_publication_year(sample_data):

    sample_data.loc[0, "year"] = ""

    results = publications_by_year(sample_data)

    assert results.sum() == 2


def test_journal_whitespace(sample_data):

    sample_data["journal"] = [
        "Nature",
        " Nature ",
        "   "
    ]

    assert top_journals(sample_data).to_dict() == {
        "Nature": 2
    }

    assert database_statistics(
        sample_data
    )["unique_journals"] == 1
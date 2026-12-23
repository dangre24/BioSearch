
import pytest
from unittest.mock import patch

from services.pubmed import (
    search_pubmed,
    fetch_pubmed_details
)


def test_empty_query():
    with patch("services.pubmed.Entrez.email", "test@example.com"):
        with pytest.raises(ValueError, match="Search query"):
            search_pubmed("")


def test_whitespace_query():
    with patch("services.pubmed.Entrez.email", "test@example.com"):
        with pytest.raises(ValueError, match="Search query"):
            search_pubmed("   ")


def test_invalid_result_limit():
    with patch("services.pubmed.Entrez.email", "test@example.com"):
        with pytest.raises(ValueError, match="max_results"):
            search_pubmed(
                query="BRCA1",
                max_results=0
            )


def test_empty_publication_ids():
    assert fetch_pubmed_details([]) == []


@patch("services.pubmed.Entrez.email", "test@example.com")
@patch("services.pubmed.requests.post")
def test_valid_search(post):
    post.return_value.json.return_value = {"esearchresult": {"idlist": ["123456", "789012"]}}
    assert search_pubmed("BRCA1", 2) == ["123456", "789012"]
    sent = post.call_args.kwargs["data"]
    assert sent["db"] == "pubmed" and sent["term"] == "BRCA1"
    assert sent["retmax"] == 2 and sent["sort"] == "relevance"
    assert sent["retmode"] == "json"

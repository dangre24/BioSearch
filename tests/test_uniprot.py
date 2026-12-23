
from unittest.mock import patch, Mock

import pytest

from services.uniprot import search_uniprot


def test_empty_query():
    with pytest.raises(ValueError):
        search_uniprot("")


def test_whitespace_query():
    with pytest.raises(ValueError):
        search_uniprot("   ")


def test_invalid_result_limit():
    with pytest.raises(ValueError):
        search_uniprot("BRCA1", 0)

    with pytest.raises(ValueError):
        search_uniprot("BRCA1", 101)


@patch("services.uniprot.requests.get")
def test_empty_results(mock_get):
    response = Mock()
    response.json.return_value = {"results": []}
    mock_get.return_value = response

    assert search_uniprot("BRCA1") == []


@patch("services.uniprot.requests.get")
def test_valid_protein_search(mock_get):
    response = Mock()

    response.json.return_value = {
        "results": [
            {
                "primaryAccession": "TEST001",
                "entryType": "UniProtKB reviewed (Swiss-Prot)",
                "proteinDescription": {
                    "recommendedName": {
                        "fullName": {
                            "value": "Example protein"
                        }
                    }
                },
                "genes": [
                    {
                        "geneName": {
                            "value": "TEST"
                        }
                    }
                ],
                "organism": {
                    "scientificName": "Homo sapiens"
                },
                "sequence": {
                    "value": "MAGK",
                    "length": 4,
                    "molWeight": 405
                },
                "comments": [
                    {
                        "commentType": "FUNCTION",
                        "texts": [
                            {"value": "Example protein function."}
                        ]
                    }
                ]
            }
        ]
    }

    mock_get.return_value = response

    results = search_uniprot("TEST")

    assert len(results) == 1

    protein = results[0]

    assert protein["accession"] == "TEST001"
    assert protein["gene"] == "TEST"
    assert protein["organism"] == "Homo sapiens"
    assert protein["length"] == 4
    assert protein["sequence"] == "MAGK"
    assert protein["reviewed"] is True
    assert protein["source"] == "UniProt"


@patch("services.uniprot.requests.get")
def test_reviewed_filter(mock_get):
    response = Mock()
    response.json.return_value = {"results": []}
    mock_get.return_value = response

    search_uniprot("BRCA1", reviewed_only=True)

    params = mock_get.call_args.kwargs["params"]

    assert "reviewed:true" in params["query"]


@patch("services.uniprot.requests.get")
def test_unreviewed_allowed(mock_get):
    response = Mock()
    response.json.return_value = {"results": []}
    mock_get.return_value = response

    search_uniprot("BRCA1", reviewed_only=False)

    params = mock_get.call_args.kwargs["params"]

    assert "reviewed:true" not in params["query"]

"""NCBI E-utilities with explicit HTTP timeouts and offline XML parsing."""
import os
import re
from xml.etree import ElementTree as ET

import requests
from Bio import Entrez

from services.http_client import ServiceError, request

Entrez.email = os.getenv("NCBI_EMAIL")
Entrez.tool = os.getenv("NCBI_TOOL", "BioSearch")
Entrez.api_key = os.getenv("NCBI_API_KEY") or None
BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"


def _post(endpoint, **fields):
    if not Entrez.email:
        raise ValueError("NCBI_EMAIL is missing from your .env file.")
    fields.update(db="pubmed", email=Entrez.email, tool=Entrez.tool)
    if Entrez.api_key:
        fields["api_key"] = Entrez.api_key
    return request("PubMed", requests.post, BASE + endpoint + ".fcgi", data=fields)


def search_pubmed(query: str, max_results: int = 10) -> list[str]:
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Search query cannot be empty.")
    if type(max_results) is not int or not 1 <= max_results <= 100:
        raise ValueError("max_results must be between 1 and 100.")
    response = _post("esearch", term=query.strip(), retmax=max_results,
                     sort="relevance", retmode="json")
    try:
        result = response.json()["esearchresult"]
        ids = result["idlist"]
        if result.get("error") or not isinstance(ids, list) or not all(
            isinstance(i, str) and i.isascii() and i.isdigit() for i in ids
        ):
            raise ValueError
        return ids
    except (ValueError, TypeError, KeyError, AttributeError):
        raise ServiceError("PubMed returned an invalid search response.") from None


def _text(node):
    return "".join(node.itertext()).strip() if node is not None else ""


def _article(record):
    citation = record.find("MedlineCitation")
    if citation is None or citation.find("Article") is None:
        raise ValueError
    article = citation.find("Article")
    pmid = _text(citation.find("PMID"))
    authors = []
    for author in article.findall("AuthorList/Author"):
        name = _text(author.find("CollectiveName")) or " ".join(filter(None, [
            _text(author.find("ForeName")) or _text(author.find("Initials")),
            _text(author.find("LastName")),
        ]))
        if name:
            authors.append(name)
    date = "Journal/JournalIssue/PubDate/"
    year = _text(article.find(date + "Year"))
    if not year:
        match = re.search(r"\b\d{4}\b", _text(article.find(date + "MedlineDate")))
        year = match.group() if match else ""
    return {
        "pmid": pmid,
        "title": _text(article.find("ArticleTitle")),
        "authors": "; ".join(authors),
        "journal": _text(article.find("Journal/Title")),
        "year": year,
        "abstract": " ".join(map(_text, article.findall("Abstract/AbstractText"))),
        "doi": _text(record.find("PubmedData/ArticleIdList/ArticleId[@IdType='doi']")),
        "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
        "source": "PubMed",
    }


def fetch_pubmed_details(pmids: list[str]) -> list[dict]:
    if isinstance(pmids, (str, bytes)):
        raise ValueError("Expected a list of PMIDs.")
    ids = list(dict.fromkeys(map(str, pmids)))
    if not all(i.isascii() and i.isdigit() for i in ids):
        raise ValueError("PMIDs must contain only digits.")
    papers = []
    for offset in range(0, len(ids), 100):
        batch = ids[offset:offset + 100]
        response = _post("efetch", id=",".join(batch), retmode="xml")
        try:
            root = ET.fromstring(response.content)
            if root.tag != "PubmedArticleSet" or root.find(".//ERROR") is not None:
                raise ValueError
            for record in root.findall("PubmedArticle"):
                paper = _article(record)
                if paper["pmid"] not in batch:
                    raise ValueError
                papers.append(paper)
        except (ET.ParseError, ValueError, LookupError):
            raise ServiceError("PubMed returned invalid article data.") from None
    return papers

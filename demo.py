"""Public-session storage and credential-free PubMed records via Europe PMC."""
import re

import requests
import streamlit as st
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from services.http_client import ServiceError, request


def workspace():
    from database import models
    from database.connection import Base, enable_foreign_keys

    if "_workspace" not in st.session_state:
        # One connection per visitor, retained across Streamlit rerun threads.
        db = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False}, hide_parameters=True)
        event.listen(db, "connect", enable_foreign_keys)
        Base.metadata.create_all(db)
        st.session_state["_workspace"] = sessionmaker(bind=db)
    return st.session_state["_workspace"]


def search_records(query, limit):
    if not query.strip() or len(query) > 500 or not 1 <= limit <= 100:
        raise ValueError("Enter a search of 1–500 characters.")
    response = request(
        "Europe PMC", requests.get, "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
        params={"query": f"({query.strip()}) AND SRC:MED", "format": "json",
                "pageSize": limit, "resultType": "core"},
    )
    try:
        records = response.json()["resultList"]["result"]
        if not isinstance(records, list):
            raise ValueError
        papers = {}
        for row in records:
            pmid = str(row.get("pmid", ""))
            if row.get("source") != "MED" or not re.fullmatch("[0-9]+", pmid):
                continue
            authors = (row.get("authorList") or {}).get("author", [])
            journal = (row.get("journalInfo") or {}).get("journal") or {}
            papers[pmid] = {
                "pmid": pmid, "title": row.get("title") or "Untitled",
                "year": row.get("pubYear") or "", "journal": journal.get("title") or "",
                "authors": "; ".join(a["fullName"] for a in authors if a.get("fullName"))
                           or row.get("authorString") or "",
                "abstract": row.get("abstractText") or "", "doi": row.get("doi") or "",
                "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/", "source": "PubMed",
            }
        return list(papers), list(papers.values())
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ServiceError("Europe PMC returned an invalid response. Try again.") from None

"""Browse saved publications without querying PubMed or changing stored records."""

import re
from html import unescape

import pandas as pd
import streamlit as st


def clean_text(value):
    """Strip common PubMed formatting tags while preserving comparison signs."""
    text = unescape(value or "")
    return re.sub(r"</?(?:i|b|em|strong|sub|sup|u)\s*>", "", text, flags=re.I)


def render_library(publications):
    st.header("Database")
    if not publications:
        st.info("Use Research Search to save your first publications.")
        return

    papers = pd.DataFrame(publications)
    for column in ("title", "abstract"):
        papers[column] = papers[column].fillna("").map(clean_text)
    for column in ("authors", "journal", "year"):
        papers[column] = papers[column].fillna("").astype(str).str.strip()

    with st.form("library_search"):

        left, right = st.columns(2)

        keyword = left.text_input(
            "Title or abstract",
            key="library_keyword"
        ).strip()

        author = right.text_input(
            "Author",
            key="library_author"
        ).strip()

        journals = left.multiselect(
            "Journal",
            sorted(set(papers["journal"]) - {""}),
            key="library_journals"
        )

        years = right.multiselect(
            "Year",
            sorted(set(papers["year"]) - {""}, reverse=True),
            key="library_years"
        )

        order = st.selectbox(
            "Sort by",
            ["Newest first", "Oldest first", "Title A–Z"]
        )

        st.form_submit_button(
            "Search Database",
            type="primary"
        )

    if keyword:
        title_hit = papers["title"].str.contains(keyword, case=False, regex=False)
        abstract_hit = papers["abstract"].str.contains(keyword, case=False, regex=False)
        papers = papers[title_hit | abstract_hit]
    if author:
        papers = papers[papers["authors"].str.contains(author, case=False, regex=False)]
    if journals:
        papers = papers[papers["journal"].isin(journals)]
    if years:
        papers = papers[papers["year"].isin(years)]

    st.caption(f"Showing {len(papers)} of {len(publications)} saved publications")
    if papers.empty:
        st.info("No matches. Try clearing a filter.")
        return

    if order == "Title A–Z":
        papers = papers.sort_values("title", key=lambda x: x.str.casefold())
    else:
        papers = papers.sort_values(
            "year", key=lambda x: pd.to_numeric(x, errors="coerce"),
            ascending=order == "Oldest first", na_position="last",
        )

    st.download_button(
        "Download filtered publications (CSV)",
        data=papers.to_csv(index=False).encode("utf-8"),
        file_name="biosearch_library.csv",
        mime="text/csv",
    )
    for paper in papers.to_dict("records"):
        with st.expander(paper["title"] or f'PMID {paper["pmid"]}'):
            st.text(f'{paper["journal"] or "Unknown journal"} · '
                    f'{paper["year"] or "Year unavailable"} · PMID {paper["pmid"]}')
            st.text(paper["authors"] or "Authors unavailable")
            st.text(paper["abstract"] or "Abstract unavailable.")
            st.link_button("View on PubMed", f'https://pubmed.ncbi.nlm.nih.gov/{paper["pmid"]}/')

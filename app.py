import json
import logging

import streamlit as st
import pandas as pd

from services.uniprot import search_uniprot
from services.settings import CACHE_SECONDS, DEMO_MODE
from demo import search_records
from services.http_client import ServiceError
from services.collection import store_results
from sqlalchemy.exc import SQLAlchemyError
from services.sequence_analysis import analyze_protein
from services.sequence_input import parse_protein_input
from database.connection import init_db
from database.operations import (
    get_search_publications,
    get_search_history,
    count_publications,
)
from services.pubmed import (
    search_pubmed,
    fetch_pubmed_details
)
from database.operations import get_all_publications
from library_page import render_library
from topics_page import render_topics
from collection_page import render_collection
from services.analytics import (
    database_statistics,
    publications_by_year,
    top_journals,
    top_authors,
)

# Only public protein lookups are cached. Never cache database writes.
lookup_proteins = (
    st.cache_data(ttl=CACHE_SECONDS, max_entries=16, show_spinner=False)(search_uniprot)
    if CACHE_SECONDS else search_uniprot
)


def render_protein_analysis(protein: dict) -> None:
    """Display biochemical analysis for a protein sequence."""

    st.subheader("Protein Sequence Analysis")

    st.caption(
        "Calculated from the amino acid sequence "
        "using Biopython ProtParam."
    )

    try:
        analysis = analyze_protein(
            protein["sequence"]
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Sequence Length",
            f'{analysis["sequence_length"]:,} aa',
            help=(
                "The total number of amino acid "
                "residues in the protein sequence."
            )
        )

        col2.metric(
            "Calculated Molecular Weight",
            f'{analysis["molecular_weight"]:,.2f} Da',
            help=(
                "The calculated average molecular mass "
                "of the unmodified polypeptide in Daltons. "
                "Does not account for post-translational "
                "modifications."
            )
        )

        col3.metric(
            "Theoretical pI",
            f'{analysis["isoelectric_point"]:.2f}',
            help=(
                "The estimated pH at which the protein "
                "has zero net electrical charge. "
                "This property is useful in protein "
                "purification and isoelectric focusing."
            )
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Aromaticity",
            f'{analysis["aromaticity"]:.2%}',
            help=(
                "The percentage of amino acids that "
                "are phenylalanine (F), tryptophan (W), "
                "or tyrosine (Y)."
            )
        )

        col2.metric(
            "Instability Index",
            f'{analysis["instability_index"]:.2f}',
            help=(
                "A sequence-based estimate of protein "
                "stability in vitro based on dipeptide "
                "composition. Values below 40 predict "
                "stability, while values of 40 or higher "
                "predict instability."
            )
        )

        col3.metric(
            "GRAVY Score",
            f'{analysis["gravy"]:.4f}',
            help=(
                "Grand Average of Hydropathy. "
                "Positive values indicate greater average "
                "hydrophobicity, while negative values "
                "indicate greater average hydrophilicity."
            )
        )

        st.metric(
            "Predicted Stability",
            analysis["stability"].removeprefix(
                "Predicted "
            ),
            help=(
                "Classification derived from the "
                "instability index. This is a computational "
                "prediction and does not establish "
                "experimental stability or cellular half-life."
            )
        )
        st.caption(
            "These properties are computational estimates "
            "derived from the primary amino acid sequence. "
            "Experimental values may differ due to protein "
            "folding, post-translational modifications, "
            "and environmental conditions."
        )

        st.divider()

        st.subheader("Amino Acid Composition")

        composition = pd.DataFrame({
            "Count": analysis["amino_acid_counts"],
            "Percentage (%)": analysis["amino_acid_percentages"],
        }).rename_axis("Amino acid").reset_index()

        measure = st.radio(
            "Bar height",
            ["Count", "Percentage (%)"],
            horizontal=True,
            key=f'composition_{protein["accession"]}',
        )

        st.bar_chart(
            composition,
            x="Amino acid",
            y=measure
        )

        st.dataframe(
            composition,
            hide_index=True
        )
        st.divider()

        st.subheader(
            "Secondary Structure Propensities"
        )

        structure = analysis["secondary_structure"]

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Helix Propensity",
            f'{structure["helix"]:.2f}%',
            help=(
                "Percentage of residues associated "
                "with alpha-helix formation."
            )
        )

        col2.metric(
            "Turn Propensity",
            f'{structure["turn"]:.2f}%',
            help=(
                "Percentage of residues associated "
                "with protein turns."
            )
        )

        col3.metric(
            "Sheet Propensity",
            f'{structure["sheet"]:.2f}%',
            help=(
                "Percentage of residues associated "
                "with beta-sheet formation."
            )
        )

        st.info(
            "These values represent amino acid "
            "composition-based propensities calculated "
            "using Biopython ProtParam. They do not "
            "represent experimentally determined "
            "secondary structures. Residue groups "
            "can overlap, so percentages may not "
            "sum to 100%."
        )
        st.divider()

        st.subheader("Download Analysis Report")

        report = {
            "accession": protein["accession"],
            "protein_name": protein["protein_name"],
            "organism": protein["organism"],
            "sequence": protein["sequence"],
            "analysis": analysis
        }

        csv_data = pd.json_normalize(
            report,
            sep="_"
        ).to_csv(index=False)

        json_data = json.dumps(
            report,
            indent=2,
            ensure_ascii=False
        )

        download_col1, download_col2 = st.columns(2)

        with download_col1:
            st.download_button(
                label="Download Analysis (CSV)",
                data=csv_data.encode("utf-8"),
                file_name=(
                    f'{protein["accession"]}'
                    "_analysis.csv"
                ),
                mime="text/csv",
                key=f'analysis_csv_{protein["accession"]}'
            )

        with download_col2:
            st.download_button(
                label="Download Analysis (JSON)",
                data=json_data.encode("utf-8"),
                file_name=(
                    f'{protein["accession"]}'
                    "_analysis.json"
                ),
                mime="application/json",
                key=f'analysis_json_{protein["accession"]}'
            )


    except ValueError as error:
        st.warning(
            f"Sequence analysis unavailable: {error}"
        )

st.set_page_config(
    page_title="BioSearch",
    page_icon="🧬",
    layout="wide"
)

try:
    if not DEMO_MODE:
        init_db()
except SQLAlchemyError:
    st.error("Database unavailable. Check DATABASE_URL and storage permissions.")
    st.stop()

st.title("🧬 BioSearch")

st.subheader(
    "Biomedical Research Intelligence Platform"
)

st.write(
    "Discover, collect, and analyze scientific "
    "literature from public biological databases."
)

st.sidebar.title("BioSearch")

if DEMO_MODE:
    st.info(
        "Your library, topics and history last for this session. Download your work before "
        "refreshing. Use public data only. Searches go to Europe PMC or UniProt."
    )

page = st.sidebar.radio(
    "Navigation",
    [
        "Research Search",
        "Analytics",
        "Search History",
        "Saved Topics",
        "Collection Monitor",
        "Database",
        "Protein Explorer",
        "Custom Sequence Analysis"
    ]
)

if page != "Custom Sequence Analysis":
    st.session_state.pop("custom_protein", None)

if page == "Research Search":

    st.header("Research Explorer")

    col1, col2 = st.columns(2)

    stored = col1.empty()
    stored.metric(
        "Stored Publications",
        count_publications()
    )

    col2.metric(
        "Data Sources",
        1
    )

    if DEMO_MODE:
        st.caption("Search PubMed records via Europe PMC. Use keywords and AND / OR. "
                   "Europe PMC syntax and ranking differ from NCBI PubMed.")
    query = st.text_input(
        "Enter a research topic", max_chars=500 if DEMO_MODE else None,
        placeholder="Example: BRCA1 breast cancer"
    )

    max_results = st.slider(
        "Maximum Publications",
        min_value=1,
        max_value=25 if DEMO_MODE else 100,
        value=20,
        step=1
    )


    if st.button("Search PubMed"):

        st.session_state.pop("publications", None)

        if not query.strip():
            st.warning("Please enter a research topic.")

        else:

            try:

                with st.spinner("Searching PubMed..."):

                    if DEMO_MODE:
                        pmids, publications = search_records(query, max_results)
                    else:
                        pmids = search_pubmed(query=query, max_results=max_results)
                        publications = fetch_pubmed_details(pmids)

                    if publications:

                        store_results(query, max_results, pmids, publications)
                        stored.metric("Stored Publications", count_publications())
                        if set(pmids) != {p["pmid"] for p in publications}:
                            st.warning("Some matching PMIDs had no article details.")

                        st.session_state["publications"] = publications

                        st.success(
                            f"Retrieved {len(publications)} publications."
                        )

                    else:
                        st.session_state["publications"] = []
                        if pmids:
                            st.warning("Matching IDs returned without article details.")
                        else:
                            st.info("No publications found.")

            except ServiceError as error:
                st.error(str(error))
            except SQLAlchemyError:
                st.error("Could not save the search. No changes were committed.")
            except Exception as error:
                logging.getLogger("biosearch.ui").warning("Search failed: %s", type(error).__name__)
                st.error("Search failed. Check your NCBI configuration.")

    if st.session_state.get("publications"):

        publications = st.session_state["publications"]

        st.divider()


        st.header("Research Results")

        df = pd.DataFrame(publications)

        st.subheader("Filter and Sort Results")

        col1, col2, col3 = st.columns(3)

        # Publication year filter
        years = sorted(
            df["year"].dropna().astype(str).unique(),
            reverse=True
        )

        selected_years = col1.multiselect(
            "Publication Year",
            options=[year for year in years if year]
        )

        # Journal filter
        journals = sorted(
            df["journal"].dropna().unique()
        )

        selected_journals = col2.multiselect(
            "Journal",
            options=journals
        )

        # Sorting options
        sort_option = col3.selectbox(
            "Sort Results",
            [
                "PubMed Order",
                "Newest First",
                "Oldest First",
                "Title A-Z"
            ]
        )

        filtered_df = df.copy()

        if selected_years:
            filtered_df = filtered_df[
                filtered_df["year"].astype(str).isin(
                    selected_years
                )
            ]

        if selected_journals:
            filtered_df = filtered_df[
                filtered_df["journal"].isin(
                    selected_journals
                )
            ]

        if sort_option in ["Newest First", "Oldest First"]:

            filtered_df = filtered_df.assign(
                sort_year=pd.to_numeric(
                    filtered_df["year"],
                    errors="coerce"
                )
            ).sort_values(
                "sort_year",
                ascending=sort_option == "Oldest First",
                na_position="last"
            ).drop(columns=["sort_year"])

        elif sort_option == "Title A-Z":

            filtered_df = filtered_df.sort_values("title")

        st.caption(
            f"Displaying {len(filtered_df)} "
            f"of {len(df)} publications"
        )

        csv_data = filtered_df.to_csv(
            index=False
        ).encode("utf-8")

        st.download_button(
            label="Download Research Dataset (CSV)",
            data=csv_data,
            file_name="biosearch_results.csv",
            mime="text/csv"
        )

        if filtered_df.empty:
            st.info("No publications match your filters.")

        for publication in filtered_df.to_dict("records"):


            with st.container(border=True):

                st.subheader(publication["title"])

                st.caption(
                    f'{publication.get("journal", "")} | '
                    f'{publication.get("year", "")}'
                )

                st.write(
                    publication.get("authors", "")
                )

                with st.expander("View Abstract"):

                    st.write(
                        publication.get("abstract")
                        or "Abstract unavailable."
                    )

                st.write(
                    f'PMID: {publication["pmid"]}'
                )

                st.link_button(
                    "View on PubMed",
                    f'https://pubmed.ncbi.nlm.nih.gov/{publication["pmid"]}/'
                )
elif page == "Collection Monitor":
    render_collection()

elif page == "Saved Topics":

    render_topics()


elif page == "Search History":

    st.header("Search History")

    history = get_search_history()

    if not history:

        st.info(
            "Search PubMed from Research Search "
            "to start your history."
        )

    else:

        st.metric(
            "Saved searches",
            len(history)
        )

        st.caption(
            "Each row is a saved search. Times are in UTC."
        )

        table = pd.DataFrame(history).rename(columns={
            "id": "Search ID",
            "searched_at": "Date and time (UTC)",
            "query": "Query",
            "source": "Source",
            "max_results": "Requested limit",
            "results_count": "Retrieved",
            "new_publications": "New publications",
            "duplicates_skipped": "Duplicates skipped",
        })

        st.dataframe(
            table,
            hide_index=True
        )
        st.subheader("Reopen a saved search")
        labels = {
            row["id"]: f'#{row["id"]} · {row["query"]} · {row["searched_at"]:%Y-%m-%d %H:%M} UTC'
            for row in history
        }
        selected_id = st.selectbox(
            "Saved search",
            options=list(labels),
            format_func=labels.get,
            index=None,
            placeholder="Choose a search to view its papers",
        )

        if selected_id is not None:
            papers = get_search_publications(selected_id)
            if not papers:
                st.info("No publications are linked to this search.")
            else:
                st.caption(f"{len(papers)} linked publications · Sorted by title")
                for paper in papers:
                    with st.expander(paper["title"]):
                        st.text(f'{paper["journal"] or "Unknown journal"} · '
                                f'{paper["year"] or "Year unavailable"}')
                        st.text(paper["authors"] or "Authors unavailable")
                        st.write(paper["abstract"] or "Abstract unavailable.")
                        st.link_button(
                            "View on PubMed",
                            f'https://pubmed.ncbi.nlm.nih.gov/{paper["pmid"]}/',
                        )

elif page == "Database":

    render_library(get_all_publications())

elif page == "Analytics":

    st.header("Research Analytics")

    st.write(
        "Analyze scientific literature collected "
        "in the BioSearch database."
    )

    publications = get_all_publications()

    if not publications:

        st.info("No publications stored yet.")

    else:

        df = pd.DataFrame(publications)

        stats = database_statistics(df)

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Publications",
            stats["total_publications"]
        )

        col2.metric(
            "Unique Journals",
            stats["unique_journals"]
        )

        col3.metric(
            "Unique Authors",
            stats["unique_authors"]
        )

        col4.metric(
            "With Abstracts",
            stats["publications_with_abstracts"]
        )

        st.divider()

        st.subheader("Publications by Year")

        st.bar_chart(
            publications_by_year(df)
        )

        st.divider()

        col1, col2 = st.columns(2)

        with col1:

            st.subheader("Top 10 Journals")

            st.bar_chart(
                top_journals(df),
                horizontal=True
            )

        with col2:

            st.subheader("Top 10 Authors")

            st.bar_chart(
                top_authors(df),
                horizontal=True
            )

        st.divider()

        st.subheader("Research Dataset")

        st.dataframe(
            df[["pmid", "title", "journal", "year"]],
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "Download Complete Research Database",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name="biosearch_database.csv",
            mime="text/csv"
        )

elif page == "Protein Explorer":

    st.header("Protein Explorer")

    st.write(
        "Discover and analyze protein information "
        "from the UniProt biological database."
    )

    protein_query = st.text_input(
        "Enter a protein name, gene, or UniProt accession",
        placeholder="BRCA1, TP53, DNMT3A",
        max_chars=500 if DEMO_MODE else None,
        key="protein_query"
    )

    col1, col2 = st.columns(2)

    with col1:
        protein_limit = st.slider(
            "Maximum Proteins",
            min_value=1,
            max_value=25 if DEMO_MODE else 100,
            value=10,
            step=1
        )

    with col2:
        reviewed_only = st.checkbox(
            "Reviewed proteins only",
            value=True
        )

        human_only = st.checkbox(
            "Human proteins only",
            value=True
        )

    if st.button("Search UniProt"):
        st.session_state.pop("protein_results", None)

        if not protein_query.strip():
            st.warning("Please enter a protein or gene.")

        else:
            query = protein_query.strip()

            if human_only:
                query = f"({query}) AND organism_id:9606"

            try:
                with st.spinner("Retrieving protein data..."):

                    proteins = lookup_proteins(
                        query,
                        protein_limit,
                        reviewed_only=reviewed_only
                    )

                st.session_state["protein_results"] = proteins

                if proteins:
                    st.success(
                        f"Retrieved {len(proteins)} proteins."
                    )
                else:
                    st.warning("No proteins found.")

            except Exception as error:
                st.session_state["protein_results"] = []
                logging.getLogger("biosearch.ui").warning("Protein lookup: %s", type(error).__name__)
                st.error(str(error) if isinstance(error, ServiceError)
                         else "Protein search failed. Check your query or try again later.")

    proteins = st.session_state.get(
        "protein_results", []
    )

    if proteins:

        st.divider()
        st.subheader("Protein Results")

        protein_df = pd.DataFrame(proteins)

        all_fasta = "\n".join(
            f'>{p["accession"]} {p["protein_name"]}\n'
            f'{p["sequence"]}\n'
            for p in proteins
        )

        download_col1, download_col2 = st.columns(2)

        with download_col1:
            st.download_button(
                label="Download All Proteins (CSV)",
                data=protein_df.to_csv(index=False).encode("utf-8"),
                file_name="biosearch_proteins.csv",
                mime="text/csv"
            )

        with download_col2:
            st.download_button(
                label="Download All Sequences (FASTA)",
                data=all_fasta,
                file_name="biosearch_proteins.fasta",
                mime="text/plain"
            )

        for protein in proteins:

            with st.container(border=True):

                st.subheader(protein["protein_name"])

                st.caption(
                    f'{protein["organism"]} | '
                    f'Accession: {protein["accession"]}'
                )

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "UniProt Length (aa)",
                    protein["length"]
                )

                col2.metric(
                    "UniProt Molecular Weight (Da)",
                    f'{protein["molecular_weight"]:,}'
                )

                col3.metric(
                    "Reviewed",
                    "Yes" if protein["reviewed"] else "No"
                )

                st.write(
                    f'**Gene:** {protein["gene"]}'
                )

                with st.expander("Biological Function"):
                    st.write(
                        protein["function"]
                        or "Function not available."
                    )

                with st.expander("Amino Acid Sequence"):
                    st.code(
                        protein["sequence"],
                        language=None
                    )
                show_analysis = st.toggle(
                    "Analyze Protein Sequence",
                    key=f'analysis_{protein["accession"]}'
                )

                if show_analysis:
                    render_protein_analysis(protein)

                fasta_data = (
                    f'>{protein["accession"]} '
                    f'{protein["protein_name"]}\n'
                    f'{protein["sequence"]}\n'
                )

                st.download_button(
                    label="Download FASTA",
                    data=fasta_data,
                    file_name=f'{protein["accession"]}.fasta',
                    mime="text/plain",
                    key=f'fasta_{protein["accession"]}'
                )

                st.link_button(
                    "View on UniProt",
                    protein["url"]
                )


elif page == "Custom Sequence Analysis":

    st.header("Custom Sequence Analysis")

    st.write(
        "Analyze custom protein sequences using "
        "Biopython ProtParam without searching UniProt."
    )

    def clear_result():
        st.session_state.pop("custom_protein", None)

    source = st.radio(
        "Sequence source",
        ["Paste sequence", "Upload FASTA"],
        horizontal=True,
        on_change=clear_result,
    )

    uploaded = None
    text = ""

    if source == "Paste sequence":
        text = st.text_area(
            "Protein sequence or single FASTA record",
            value="MKWVTFISLLFLFSSAYS" if DEMO_MODE else "",
            max_chars=10000 if DEMO_MODE else None,
            placeholder="MKWVTFISLLFLFSSAYS",
            on_change=clear_result,
        )
    else:
        uploaded = st.file_uploader(
            "Choose a single-protein FASTA file",
            type=["fasta", "faa", "fa"],
            on_change=clear_result,
        )

    if st.button("Analyze Sequence", type="primary"):
        clear_result()
        try:
            if source == "Upload FASTA":
                if uploaded is None:
                    raise ValueError("Choose a FASTA file first.")
                text = uploaded.getvalue().decode("utf-8-sig")

            if DEMO_MODE and len(text) > 10000:
                raise ValueError("Demo input is limited to 10,000 characters.")

            name, sequence = parse_protein_input(
                text,
                require_fasta=(source == "Upload FASTA")
            )

        except UnicodeDecodeError:
            st.warning("Save the FASTA file as UTF-8 text and try again.")
        except ValueError as error:
            st.warning(str(error))
        else:
            st.session_state["custom_protein"] = {
                "accession": "custom",
                "protein_name": name,
                "organism": "Unknown",
                "sequence": sequence,
            }

    if "custom_protein" in st.session_state:
        protein = st.session_state["custom_protein"]
        st.text(protein["protein_name"])
        render_protein_analysis(protein)



else:

    st.header(page)

    st.info("This feature is under development.")

#streamlit run app.py

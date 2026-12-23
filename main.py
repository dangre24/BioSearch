from database.connection import init_db

from database.operations import (
    save_publications,
    count_publications
)
from database.operations import (
    save_publications,
    count_publications,
    save_search_history
)
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd

from services.pubmed import (
    search_pubmed,
    fetch_pubmed_details
)


def main():
    init_db()
    query = "DNMT3A DNA methylation"
    max_results = 20

    print("Welcome to BioSearch")
    print(f"Searching PubMed for: {query}")

    publication_ids = search_pubmed(
        query=query,
        max_results=max_results
    )

    print(f"Retrieved {len(publication_ids)} IDs.")

    publications = fetch_pubmed_details(
        publication_ids
    )

    if not publications:
        print("No publications found.")
        return
    # Store publications in the database
    database_results = save_publications(publications)

    save_search_history(
        query=query,
        max_results=max_results,
        results_count=len(publications),
        new_publications=database_results["inserted"],
        duplicates_skipped=database_results["skipped"],
        pmids=[publication["pmid"] for publication in publications]
    )

    print("\nDatabase Results:")
    print(f"New publications: {database_results['inserted']}")
    print(f"Duplicates skipped: {database_results['skipped']}")
    print(f"Total stored publications: {count_publications()}")
    # Convert publications into a DataFrame
    df = pd.DataFrame(publications)

    # Remove duplicate publications
    df = df.drop_duplicates(subset=["pmid"])

    # Add data provenance
    df["source"] = "PubMed"
    df["search_query"] = query
    df["retrieved_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    # Create the output directory
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)

    # Define the output file
    output_file = data_dir / "pubmed_results.csv"

    # Export the DataFrame to CSV
    df.to_csv(
        output_file,
        index=False,
        encoding="utf-8"
    )

    # Display a preview
    print("\nResearch Dataset Preview:")
    print(df[["pmid", "title", "year"]].head())

    print(f"\nTotal publications: {len(df)}")
    print(f"Total columns: {len(df.columns)}")
    print(f"Results saved to: {output_file}")


if __name__ == "__main__":
    main()

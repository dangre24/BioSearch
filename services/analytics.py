

import pandas as pd


def publications_by_year(df: pd.DataFrame):
    """Calculate publication counts by year."""

    years = pd.to_numeric(
        df["year"],
        errors="coerce"
    ).dropna().astype(int)

    return years.value_counts().sort_index()


def top_journals(df: pd.DataFrame, limit: int = 10):
    """Identify the most frequent journals."""

    journals = df["journal"].dropna().str.strip()

    return journals[
        journals != ""
    ].value_counts().head(limit)


def top_authors(df: pd.DataFrame, limit: int = 10):
    """Identify the most frequent authors."""

    authors = (
        df["authors"]
        .dropna()
        .str.split(";")
        .explode()
        .str.strip()
    )

    return authors[
        authors != ""
    ].value_counts().head(limit)


def database_statistics(df: pd.DataFrame):
    """Calculate research database statistics."""

    return {
        "total_publications": len(df),
        "unique_journals": df["journal"].str.strip().replace(
            "", pd.NA
        ).nunique(),
        "unique_authors": (
            df["authors"]
            .dropna()
            .str.split(";")
            .explode()
            .str.strip()
            .replace("", pd.NA)
            .nunique()
        ),
        "publications_with_abstracts": int(
            df["abstract"].fillna("").str.strip().ne("").sum()
        )
    }

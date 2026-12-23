
import requests

from services.http_client import ServiceError, request

UNIPROT_URL = "https://rest.uniprot.org/uniprotkb/search"


def search_uniprot(
    query: str,
    max_results: int = 10,
    reviewed_only: bool = True
) -> list[dict]:
    """Search UniProt and retrieve protein information."""

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if type(max_results) is not int or not 1 <= max_results <= 100:
        raise ValueError("Result limit must be between 1 and 100.")

    search_query = query.strip()

    if reviewed_only:
        search_query = f"({search_query}) AND reviewed:true"

    params = {
        "query": search_query,
        "format": "json",
        "size": max_results,
    }

    response = request("UniProt", requests.get, UNIPROT_URL, params=params)
    try:
        data = response.json()
        if not isinstance(data["results"], list):
            raise ValueError
        return _parse(data)
    except (ValueError, TypeError, KeyError, AttributeError, IndexError):
        raise ServiceError("UniProt returned invalid protein data.") from None


def _parse(data):
    proteins = []
    seen = set()

    for entry in data.get("results", []):

        accession = entry.get("primaryAccession", "")

        if not isinstance(accession, str) or not accession or accession in seen:
            raise ValueError
        seen.add(accession)

        description = entry.get("proteinDescription", {})

        recommended = description.get(
            "recommendedName", {}
        )

        protein_name = recommended.get(
            "fullName", {}
        ).get("value", "")

        if not protein_name:
            submitted = description.get("submissionNames", [])
            if submitted:
                protein_name = submitted[0].get(
                    "fullName", {}
                ).get("value", "Unknown")
            else:
                protein_name = "Unknown"

        genes = entry.get("genes", [])

        gene_names = [
            gene.get("geneName", {}).get("value", "")
            for gene in genes
        ]

        organism = entry.get("organism", {})
        sequence = entry.get("sequence", {})

        functions = []

        for comment in entry.get("comments", []):
            if comment.get("commentType") == "FUNCTION":
                for text in comment.get("texts", []):
                    functions.append(text.get("value", ""))

        proteins.append({
            "accession": accession,
            "protein_name": protein_name,
            "gene": ", ".join(filter(None, gene_names)),
            "organism": organism.get("scientificName", ""),
            "sequence": sequence.get("value", ""),
            "length": sequence.get("length", 0),
            "molecular_weight": sequence.get("molWeight", 0),
            "function": " ".join(functions),
            "reviewed": entry.get("entryType", "").startswith(
                "UniProtKB reviewed"
            ),
            "source": "UniProt",
            "url": f"https://www.uniprot.org/uniprotkb/{accession}"
        })

    return proteins

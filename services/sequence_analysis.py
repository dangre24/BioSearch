
from Bio.SeqUtils.ProtParam import ProteinAnalysis


VALID_AMINO_ACIDS = set("ACDEFGHIKLMNPQRSTVWY")


def normalize_protein(sequence: str) -> str:
    """Normalize and validate a protein sequence."""

    sequence = "".join(sequence.split())

    if not sequence:
        raise ValueError("Enter a nonempty protein sequence.")

    if not sequence.isascii():
        raise ValueError("Use standard one-letter amino acid codes.")

    sequence = sequence.upper()

    invalid = set(sequence) - VALID_AMINO_ACIDS

    if invalid:
        raise ValueError(
            f"Invalid amino acids: {', '.join(sorted(invalid))}"
        )

    return sequence


def analyze_protein(sequence: str) -> dict:
    """Calculate biochemical properties of a protein."""

    sequence = normalize_protein(sequence)


    analysis = ProteinAnalysis(sequence)

    helix, turn, sheet = analysis.secondary_structure_fraction()

    instability = analysis.instability_index()

    composition = analysis.count_amino_acids()

    percentages = {
        amino_acid: round(count / len(sequence) * 100, 2)
        for amino_acid, count in composition.items()
    }

    return {
        "sequence_length": len(sequence),
        "molecular_weight": round(
            analysis.molecular_weight(), 2
        ),
        "isoelectric_point": round(
            analysis.isoelectric_point(), 2
        ),
        "aromaticity": round(
            analysis.aromaticity(), 4
        ),
        "instability_index": round(instability, 2),
        "stability": (
            "Predicted Stable"
            if instability < 40
            else "Predicted Unstable"
        ),
        "gravy": round(analysis.gravy(), 4),
        "amino_acid_counts": composition,
        "amino_acid_percentages": percentages,
        "secondary_structure": {
            "helix": round(helix * 100, 2),
            "turn": round(turn * 100, 2),
            "sheet": round(sheet * 100, 2)
        }
    }

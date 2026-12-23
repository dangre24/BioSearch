
import pytest

from services.sequence_analysis import analyze_protein


def test_empty_sequence():
    with pytest.raises(ValueError):
        analyze_protein("")


def test_whitespace_sequence():
    with pytest.raises(ValueError):
        analyze_protein("   ")


def test_invalid_amino_acids():
    with pytest.raises(ValueError):
        analyze_protein("ABCXYZ")


def test_valid_sequence():
    result = analyze_protein("ACDEFGHIKLMNPQRSTVWY")

    assert result["sequence_length"] == 20
    assert result["molecular_weight"] > 0
    assert 0 <= result["isoelectric_point"] <= 14


def test_lowercase_sequence():
    result = analyze_protein("acdefg")

    assert result["sequence_length"] == 6


def test_sequence_with_spaces():
    result = analyze_protein("ACD EFG\nHIK")

    assert result["sequence_length"] == 9


def test_amino_acid_counts():
    result = analyze_protein("AAACCG")

    counts = result["amino_acid_counts"]

    assert counts["A"] == 3
    assert counts["C"] == 2
    assert counts["G"] == 1


def test_amino_acid_percentages():
    result = analyze_protein("AACC")

    percentages = result["amino_acid_percentages"]

    assert percentages["A"] == 50.0
    assert percentages["C"] == 50.0


def test_aromaticity():
    result = analyze_protein("FWYAAA")

    assert result["aromaticity"] == pytest.approx(0.5)


def test_stability_classification():
    result = analyze_protein("MKWVTFISLLFLFSSAYS")

    assert result["stability"] == "Predicted Stable"


def test_secondary_structure():
    result = analyze_protein("ACDEFGHIKLMNPQRSTVWY")

    structure = result["secondary_structure"]

    assert 0 <= structure["helix"] <= 100
    assert 0 <= structure["turn"] <= 100
    assert 0 <= structure["sheet"] <= 100

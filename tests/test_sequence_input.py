import pytest

from services.sequence_input import parse_protein_input


def test_normalizes_plain_text():
    assert parse_protein_input(" ac d\ne ") == ("User-provided sequence", "ACDE")


def test_uploaded_fasta_preserves_description():
    text = ">id1 Example protein\nmkW\nvt\n"
    assert parse_protein_input(text, require_fasta=True) == ("Example protein", "MKWVT")


def test_pasted_fasta_uses_id_when_description_missing():
    assert parse_protein_input(">id1\nACDE") == ("id1", "ACDE")


@pytest.mark.parametrize("text, message", [
    ("   \n", "nonempty file"),
    (">id1\n", "nonempty protein sequence"),
    (">\nACDE", "identifier"),
    (">one\nAC\n>two\nDE", "exactly one FASTA record"),
    ("ACDX", "Invalid amino acids: X"),
    (">id1\nAC*", r"Invalid amino acids: \*"),
])
def test_rejects_invalid_input(text, message):
    with pytest.raises(ValueError, match=message):
        parse_protein_input(text)


def test_upload_requires_header():
    with pytest.raises(ValueError, match="must start with >"):
        parse_protein_input("ACDE", require_fasta=True)

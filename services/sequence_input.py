"""Read a single custom protein from pasted text or FASTA."""

from io import StringIO

from Bio import SeqIO

from services.sequence_analysis import normalize_protein


def parse_protein_input(text: str, *, require_fasta: bool = False) -> tuple[str, str]:
    """Return the display name and normalized sequence, or raise ValueError."""
    text = text.removeprefix("\ufeff").strip()
    if not text:
        raise ValueError("Enter a protein sequence or choose a nonempty file.")

    name = "User-provided sequence"
    if text.startswith(">"):
        if sum(line.startswith(">") for line in text.splitlines()) != 1:
            raise ValueError("Provide exactly one FASTA record.")
        record = SeqIO.read(StringIO(text), "fasta")
        if not record.id:
            raise ValueError("Enter an identifier after >.")
        name = record.description.removeprefix(record.id).strip() or record.id
        text = str(record.seq)
    elif require_fasta:
        raise ValueError("A FASTA file must start with > and a header.")

    return name, normalize_protein(text)
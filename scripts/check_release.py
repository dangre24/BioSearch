"""Check tracked paths and common credential formats without logging values."""
from pathlib import Path
import re
import subprocess

SECRET = re.compile(
    rb"-----BEGIN [A-Z ]*PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{30,}|"
    rb"github_pat_[A-Za-z0-9_]{40,}|AKIA[A-Z0-9]{16}|"
    rb"\w+://[^/\s:]+:[^/\s@]+@|(?im:^\s*NCBI_API_KEY\s*=\s*[a-z0-9]{16,})"
)


def unsafe(path):
    name = path.name.lower()
    return (
        any(part.lower() in {"data", ".venv", ".git", "__pycache__"} for part in path.parts)
        or (name.startswith(".env") and name != ".env.example")
        or name in {"secrets.toml", "credentials.json"}
        or re.search(r"\.(db|sqlite3?)(-.*)?$|\.(csv|log|pem|key|fasta|faa|fa|json)$", name)
        or path.is_symlink()
        or SECRET.search(path.read_bytes())
    )


if __name__ == "__main__":
    paths = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
    flagged = [name for name in paths if name and unsafe(Path(name))]
    if flagged:
        raise SystemExit(f"Review excluded files or possible credentials in {flagged}")
    print("Release checks passed.")

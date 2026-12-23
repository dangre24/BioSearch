"""Small fictional dataset for the public dashboard."""


def example_publications():
    rows = [
        (2022, "Demo Genetics", "Author A", ""),
        (2023, "Demo Biology", "Author B; Author C", "Example summary"),
        (2023, "Demo Genetics", "Author A; Author B", "Example summary"),
        (2024, "Demo Biology", "Author C", ""),
        (2024, "Demo Genetics", "Author D", "Example summary"),
        (2024, "Demo Methods", "Author A; Author D", "Example summary"),
    ]
    return [
        dict(pmid=f"Demo-{i}", title=f"Example study {i}", year=year, journal=journal, authors=authors, abstract=abstract)
        for i, (year, journal, authors, abstract) in enumerate(rows, 1)
    ]

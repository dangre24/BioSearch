# BioSearch project status

Phase 9 prepared locally · Development branch `main`

## Resume here

Follow [DEPLOYMENT.md](DEPLOYMENT.md) for publication approval, GitHub CI and Render verification. Scheduling remains opt-in. Run a live PubMed and UniProt smoke test before release.

## Milestones

| Phase | Status | What works |
| --- | --- | --- |
| 1 | Complete | PubMed searches and metadata retrieval through NCBI E-utilities |
| 2 | Complete | SQLite storage through SQLAlchemy, PMID deduplication, search associations, and missing-year repair |
| 3 | Complete | Streamlit research search, filters, sorting, abstracts, links, and dataset downloads |
| 4 | Complete | Publication statistics, yearly trends, journal and author rankings, and database export |
| 5 | Complete | UniProt search, reviewed and human filters, protein cards, individual and bulk FASTA, and bulk CSV |
| 6 | Complete | Shared analysis dashboard for UniProt, pasted sequences, and single-record FASTA uploads |
| 7 | Complete locally | Search history, library, reusable topics, batch and recurring collection, monitoring |
| 8 | Complete locally | Bounded API retries, safe error reporting, cache limits, validation and atomic search storage |
| 9 | Prepared locally | Offline demo, release checks, GitHub Actions and Render Blueprint |

## Phase 6 implementation

- `services/sequence_input.py` parses plain text or one FASTA record and extracts a display name. It calls the shared sequence validator.
- `services/sequence_analysis.py` normalizes input, checks the 20 supported amino acid codes, and calculates ProtParam properties, composition, and propensity groups.
- `app.py` renders the shared dashboard, count and percentage chart, composition table, and CSV and JSON reports. Changing custom input or leaving the page clears old results.
- A new PubMed search clears the previous results before the request. Journal statistics and rankings both trim whitespace.

## Verification

Phase 8 checkpoint — 112 automated tests with mocked PubMed calls and isolated databases. Coverage includes pausing, duplicate polling, catch-up windows, deduplication, failed and empty runs, transactional rollback, and monitor controls.

Run from the repository root with the virtual environment active.

```bash
DATABASE_URL=sqlite:///:memory: python -m pytest -q
git status --short
git diff --check
```

The Streamlit tests cover manual input, FASTA upload, multiple-record rejection, stale custom results after input changes, chart interactions, and a simulated PubMed timeout. Live API availability and browser downloads require separate checks.

For a manual smoke test, analyze `MKWVTFISLLFLFSSAYS` as plain text and as one FASTA record. Expect 18 residues and a calculated mass of 2,140.54 Da. Switch chart units and compare the CSV and JSON reports. Leave the page and return to check that old results have cleared.

## Limitations

- Custom analysis accepts one protein at a time. The parser cannot establish sequence type from overlapping DNA and protein alphabets alone.
- Structure propensity groups overlap. Their percentages need not total 100%. The stability classification is a sequence-based estimate.
- Collection uses bounded, relevance-ranked entry-date windows. See README.md for operating limits. No background service is automatically installed.
- Local research data and credentials must stay out of Git. Preserve the existing SQLite database during development.

## Next milestones

1. **Phase 9** — Verify remote CI and public demo after approval. Personal storage remains local.
2. **Phase 10** — Complete portfolio documentation with screenshots, reproducible examples, and scientific references.

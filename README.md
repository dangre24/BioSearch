# BioSearch

BioSearch is a local Streamlit application for exploring biomedical literature and analyzing protein sequences. You can build a collection of PubMed papers, explore publication trends, and compare UniProt annotations with properties calculated from the amino acid sequence.

[Open BioSearch](https://biosearch-demo.onrender.com) · [Deployment guide](DEPLOYMENT.md) · [Automated checks](https://github.com/dangre24/BioSearch/actions)

## Try the public workspace

1. Search for `BRCA1 AND breast cancer` in Research Search. Public searches use [Europe PMC](https://europepmc.org/) restricted to PubMed records. Search syntax and rankings can differ from NCBI.
2. Explore the results in Analytics, Search History and Database. Download the papers you want to keep before refreshing.
3. Save and run a query in Saved Topics. Collection Monitor shows your manual attempts. Recurring collection requires the local app.
4. In Protein Explorer, search for `accession:P04637` or try Custom Sequence Analysis below.

The public app limits each search to 25 results. Each browser session has a separate temporary library. Use public data only. Literature and protein queries go to Europe PMC and UniProt respectively. Local installations retain SQLite storage and use NCBI directly.

## Try a protein analysis

After starting the app, open **Custom Sequence Analysis**, choose **Paste sequence**, and paste this example.

```fasta
>example Example peptide
MKWVTFISLLFLFSSAYS
```

Click **Analyze Sequence**. With the pinned dependencies, the dashboard should show **18 residues** and a calculated molecular weight of **2,140.54 Da**. Switch the composition chart from counts to percentages, then download the CSV or JSON report. This example requires no external database query.

## Run locally

Development and testing used Python 3.12.4 on macOS. From the repository root, create a virtual environment for a fresh installation.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

For PubMed searches, copy the example configuration only if you do not already have a local configuration.

```bash
cp -n .env.example .env
```

Set `NCBI_EMAIL` in `.env` to your contact email. `NCBI_API_KEY` and `NCBI_TOOL` are optional. Keep credentials out of version control. PubMed and UniProt searches require internet access.

```bash
python -m streamlit run app.py
```

SQLite stores publications and search history in `data/biosearch.db` by default. A configured `DATABASE_URL` overrides that location.

## Workflows

| Page | What you can do |
| --- | --- |
| Research Search | Search [PubMed](https://pubmed.ncbi.nlm.nih.gov/), filter by journal or year, read abstracts, and export filtered results. The database uses PMIDs to prevent duplicate publications. |
| Analytics | Explore publication years, journals, authors, and abstract availability across stored papers. Download the collection as CSV. |
| Protein Explorer | Search [UniProtKB](https://www.uniprot.org/uniprotkb/) by gene or accession, filter reviewed or human records, and export FASTA or CSV. Try `accession:P04637` for human p53. |
| Custom Sequence Analysis | Paste a sequence or a single FASTA record, or upload a UTF-8 FASTA file with a .fa, .faa, or .fasta extension. |
| Search History | Reopen a saved search by ID to read its linked papers offline. |
| Database | Filter stored papers by keyword, author, journal, and year. Export the filtered CSV. |
| Saved Topics | Create, edit, run, or delete reusable PubMed queries. Deletion keeps previous results. |
| Collection Monitor | Configure a shared cadence and review the last 100 topic attempts. |

## Schedule collection locally

Use the same activated virtual environment and database for Streamlit and the worker. Configure NCBI_EMAIL before live searches. Restart Streamlit after upgrading so initialization creates the two additional tables. Existing tables are preserved.

1. Add at least one query in **Saved Topics**. Run Search executes that topic immediately.
2. In **Collection Monitor**, choose Hourly, Daily, or Weekly and click **Save schedule**. The first run is due one interval later. Saving again resets that timer.
3. From a separate terminal in the project folder, start the worker and keep it running.

```bash
source .venv/bin/activate
python collect_topics.py --watch
```

The worker polls every minute while the Mac is awake. Refresh activity to see the last poll and UTC run times. Ctrl+C stops the worker. Save Off to pause future runs. Already started jobs can finish. A worker is not installed at login.

- `python collect_topics.py` immediately runs every topic, even when scheduling is off.
- `python collect_topics.py --due` checks the schedule once, suitable for an external timer. Use one worker per database.
- Scheduled queries include an inclusive PubMed entry-date (EDAT) window from the previous interval through today. Entry dates differ from publication dates. After downtime, one catch-up pass covers the elapsed window. Full-day overlap can return the same papers again. PMIDs prevent duplicate storage.
- The existing relevance ranking and topic limit apply. Busy queries may omit matches. This is a bounded monitor, not a comprehensive publication alert. Failed attempts are logged, with no automatic replay. Run a manual search to investigate gaps.
- The monitor records saved-topic attempts from the UI, batch command and scheduled worker. Direct Research Search activity remains separate. Running rows can persist after abrupt termination. Search History contains runs with stored papers. Exit code 1 signals an incomplete or failed batch.


## Reliability settings

The app and collection worker load the project-root `.env` without overriding existing environment variables. Restart both processes after changing these optional integer settings.

| Variable | Default | Allowed | Meaning |
| --- | ---: | ---: | --- |
| BIOSEARCH_READ_TIMEOUT | 30 | 1–120 | Read timeout in seconds per HTTP attempt |
| BIOSEARCH_ATTEMPTS | 3 | 1–5 | Total attempts including the first request |
| BIOSEARCH_CACHE_SECONDS | 300 | 0–3600 | UniProt results lifetime in Streamlit. Zero disables caching |
| BIOSEARCH_DB_WAIT | 15 | 1–60 | SQLite lock wait in seconds |

Requests use a five-second connection timeout. A read timeout limits inactivity, not total job duration. Timeouts, connection errors and HTTP 408, 429, 500, 502, 503 and 504 trigger exponential backoff. A Retry-After value above 30 seconds ends the current lookup and blocks early retries locally. Requests are paced per process, including retries. Run one local worker. Multiple machines or additional processes sharing an IP need coordinated rate limiting before scaling. See [NCBI guidance](https://ncbiinsights.ncbi.nlm.nih.gov/2017/11/02/new-api-keys-for-the-e-utilities/).

Search uses NCBI ESearch JSON and EFetch XML. XML parsing preserves text within inline formatting. Article retrieval uses batches of up to 100 PMIDs and supports PubmedArticle records. The Streamlit cache holds up to 16 UniProt lookups across local sessions. PubMed collection, database writes and custom sequence input bypass it.

Streamlit research searches and saved-topic collection commit publications, search history and links together. A failed write rolls back the transaction. Application warnings go to the terminal with service and failure type or status. Avoid sharing full terminal output or framework tracebacks without review.

Run `python -m pip check` to verify installed dependencies and `python -m pytest tests/test_reliability.py -q` to check simulated outages, invalid responses, cache reuse, and SQLite behavior.

## How the application works

```mermaid
flowchart TD
    A[Streamlit app] --> B[PubMed search]
    B --> C[(SQLite via SQLAlchemy)]
    C --> D[Publication analytics]
    A --> E[UniProt search]
    A --> F[Plain text or FASTA parser]
    E --> G[Biopython ProtParam]
    F --> G
    G --> H[Shared protein dashboard]
    H --> I[CSV and JSON reports]
```

The interface lives in `app.py`. The `services/` modules handle retrieval, parsing, analytics, and sequence calculations. The `database/` modules define the schema and storage operations.

## Interpreting protein results

- Check the accession and sequence length before comparing masses. A fragment and a full-length protein can share a gene name. The calculated mass assumes an unmodified polypeptide.
- The dashboard reports theoretical pI, aromaticity, GRAVY, and an instability index. The stability label is a sequence-based estimate. Experimental stability and cellular half-life require separate evidence.
- Helix, turn, and sheet values describe the fractions of residues in overlapping propensity groups. They need not sum to 100% and cannot establish a protein’s three-dimensional structure.
- The parser accepts the 20 standard amino acid codes. Ambiguous or unsupported symbols trigger a warning. A valid alphabet alone cannot establish that the input came from a protein.

## Testing

Run these commands from the repository root with the virtual environment active.

```bash
python -m pytest -q
python -m pytest tests/test_streamlit_app.py -v
```

The suite covers retrieval with mocked responses, database operations, analytics, sequence calculations, input validation, and Streamlit interactions. The Phase 8 checkpoint had 112 passing tests. These checks do not establish live service availability.

## Roadmap

| Phase | Scope | Status |
| --- | --- | --- |
| 1–3 | PubMed integration, relational storage, and Streamlit interface | Complete |
| 4–5 | Research analytics and UniProt integration | Complete |
| 6 | Protein sequence analysis and downloadable reports | Complete |
| 7 | Search history, dataset management, and scheduled collection | Complete locally |
| 8 | Reliability, integration tests, and API error handling | Complete locally |
| 9 | GitHub Actions and public deployment | Published |
| 10 | Portfolio documentation, screenshots, and examples | In progress |

## Data sources and software

BioSearch retrieves publications through [NCBI Entrez](https://www.ncbi.nlm.nih.gov/books/NBK25501/) and protein records through [UniProt](https://www.uniprot.org/). [Biopython](https://biopython.org/) provides sequence parsing and ProtParam calculations. Pandas powers tabular analysis, Streamlit renders the interface, and Pytest runs the tests.

## Author

Daniel Greene · Biochemistry undergraduate at Purdue University

# BioSearch

**A biomedical literature workspace and protein sequence analyzer built by Daniel Greene.**

[Launch BioSearch](https://biosearch-demo.onrender.com) · [Installation](#run-locally) · [Architecture](#architecture) · [Testing](#testing) · [Deployment](DEPLOYMENT.md)

[![BioSearch checks](https://github.com/dangre24/BioSearch/actions/workflows/ci.yml/badge.svg)](https://github.com/dangre24/BioSearch/actions/workflows/ci.yml)

## Scientific motivation

A gene name can lead to thousands of articles and several different protein sequences. Which papers came from a particular search? Which sequence produced a reported molecular weight? BioSearch keeps the links between searches and papers, and puts each UniProt accession beside the measurements calculated from its sequence.

## Worked example · Human p53

In **Protein Explorer**, search for `accession:P04637`, then enable **Analyze Protein Sequence**. Compare the [human p53 entry](https://www.uniprot.org/uniprotkb/P04637/entry) with the calculations below.

![Protein Explorer showing human p53, its UniProt accession, and the sequence analysis dashboard](docs/images/p53.png)

| Measurement | Result | Interpretation |
| --- | ---: | --- |
| Sequence length | 393 residues | The retrieved sequence and the sequence passed to ProtParam have the same length. |
| Average molecular mass | 43,652.71 Da | Rounding to whole daltons gives the UniProt value of 43,653 Da. |
| Theoretical pI | 6.33 | Estimated pH at which the sequence has zero net charge. |
| GRAVY | −0.7562 | The mean residue score falls on the hydrophilic side of the Kyte–Doolittle scale. |

Switch **Bar height** from **Count** to **Percentage (%)**. Alanine occurs 24 times, so its share is 24 ÷ 393 × 100 = **6.11%**. This normalization makes it easier to compare proteins of different lengths.

![Amino acid counts and percentages for p53 with composition-based secondary structure propensities](docs/images/composition.png)

## Worked example · A literature collection

Search **Research Search** for `BRCA1 AND breast cancer` with a limit of 20. Repeat the query, then open **Search History** and compare the two search IDs. A paper returned both times should appear under both searches and occupy one row in **Database**. The PMID identifies the paper, while each search ID identifies a retrieval event.

Open **Analytics** to inspect the year distribution and export the collection. Live results can change. Record the query, retrieval date, provider and result limit alongside the CSV. The chart describes the collected sample, so it cannot establish a field-wide publication trend.

| | Public website | Local installation |
| --- | --- | --- |
| Literature source | PubMed records through Europe PMC | NCBI E-utilities |
| Storage | Separate in-memory library per browser session | SQLite on disk by default |
| Search limit | 25 results per request | 100 results per request |
| Topic collection | Manual runs and activity log | Manual runs and optional scheduling |

Use only public data online. Download results before refreshing. Literature and protein queries go to Europe PMC and UniProt respectively. Query syntax and ranking can differ between providers.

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
| Collection Monitor | Review the last 100 topic attempts. Configure recurring collection locally. |

## Architecture

```mermaid
flowchart LR
    UI[Streamlit interface] --> Q[Research search and topics]
    Q -->|Public| E[Europe PMC]
    Q -->|Local| N[NCBI E-utilities]
    E --> S[SQLAlchemy transactions]
    N --> S
    W[Optional local worker] --> N
    S --> DB[(SQLite)]
    DB --> A[Library, history and analytics]
    UI --> U[UniProtKB]
    UI --> F[FASTA or plain text]
    U --> P[Biopython ProtParam]
    F --> P
    P --> R[Protein dashboard and reports]
```

| Layer | Technology and implementation |
| --- | --- |
| Interface | Python 3.12 and Streamlit in [app.py](app.py), with separate library, topic and monitoring pages |
| Data retrieval | Requests, response validation, pacing and bounded retries in [services](services/) |
| Storage | SQLAlchemy and SQLite with a many-to-many relationship between searches and publications in [database](database/) |
| Analysis | pandas for literature summaries and Biopython for [sequence calculations](services/sequence_analysis.py) |
| Delivery | [pytest](tests/), [GitHub Actions](.github/workflows/ci.yml) and a [Render Blueprint](render.yaml) |

## Run locally

Development and testing used Python 3.12.4 on macOS. Clone the repository and create a virtual environment for a fresh installation.

```bash
git clone https://github.com/dangre24/BioSearch.git
cd BioSearch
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

## Offline example · Single FASTA record

After starting the app, open **Custom Sequence Analysis**, choose **Paste sequence**, and paste this example.

```fasta
>example Example peptide
MKWVTFISLLFLFSSAYS
```

Click **Analyze Sequence**. With the pinned dependencies, the dashboard should show **18 residues** and a calculated molecular weight of **2,140.54 Da**. Switch the composition chart from counts to percentages, then download the CSV or JSON report. This example requires no external database query.

## Scientific limitations

- Check the accession and sequence length before comparing masses. A fragment and a full-length protein can share a gene name. The calculated mass assumes an unmodified polypeptide.
- The dashboard reports theoretical pI, aromaticity, GRAVY, and an instability index. The stability label is a sequence-based estimate. Experimental stability and cellular half-life require separate evidence.
- Helix, turn, and sheet values describe the fractions of residues in overlapping propensity groups. They need not sum to 100% and cannot establish a protein’s three-dimensional structure.
- The parser accepts the 20 standard amino acid codes. Ambiguous or unsupported symbols trigger a warning. A valid alphabet alone cannot establish that the input came from a protein.

## Testing

Run these commands from the repository root with the virtual environment active.

```bash
python -m pip check
DATABASE_URL=sqlite:///:memory: python -m pytest -q
python -m pytest tests/test_streamlit_app.py -v
```

The suite covers retrieval with mocked responses, database operations, analytics, sequence calculations, input validation, and Streamlit interactions. The public workspace test also checks that two visitors cannot see each other’s library and topics. These checks do not establish live service availability.

## Local operations

<details>
<summary>Scheduling, recovery and API settings</summary>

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

Local search uses NCBI ESearch JSON and EFetch XML. XML parsing preserves text within inline formatting. Article retrieval uses batches of up to 100 PMIDs and supports PubmedArticle records. The Streamlit cache holds up to 16 UniProt lookups across local sessions. PubMed collection, database writes and custom sequence input bypass it.

Streamlit research searches and saved-topic collection commit publications, search history and links together. A failed write rolls back the transaction. Application warnings go to the terminal with service and failure type or status. Avoid sharing full terminal output or framework tracebacks without review.

Run `python -m pip check` to verify installed dependencies and `python -m pytest tests/test_reliability.py -q` to check simulated outages, invalid responses, cache reuse, and SQLite behavior.

</details>

## Future development

- **Reproducibility** — Export a search manifest with the provider, query, timestamp, limits and returned identifiers.
- **Literature review** — Compare two saved searches by shared and unique PMIDs.
- **Protein context** — Link UniProt entries to experimental structures and identify which residues each structure covers.

## Data sources and scientific references

- [PubMed](https://pubmed.ncbi.nlm.nih.gov/) supplies publication records. The local app uses [NCBI E-utilities](https://www.ncbi.nlm.nih.gov/books/NBK25501/). The public app uses the [Europe PMC REST API](https://europepmc.org/RestfulWebService) with the MED source filter. Cite the original publications when reusing results.
- [UniProtKB](https://www.uniprot.org/) supplies accessions, sequences and annotations. See [UniProt attribution and licensing](https://www.uniprot.org/help/license).
- Cock et al. (2009). [Biopython: freely available Python tools for computational molecular biology and bioinformatics](https://doi.org/10.1093/bioinformatics/btp163). See also the [ProtParam implementation](https://biopython.org/docs/latest/api/Bio.SeqUtils.ProtParam.html).
- Kyte and Doolittle (1982). [A simple method for displaying the hydropathic character of a protein](https://pubmed.ncbi.nlm.nih.gov/7108955/). Basis for the hydropathy scale.
- Guruprasad, Reddy and Pandit (1990). [Instability index and dipeptide composition](https://pubmed.ncbi.nlm.nih.gov/2075190/). Basis for the sequence stability estimate.

## Author

Daniel Greene · Biochemistry undergraduate at Purdue University

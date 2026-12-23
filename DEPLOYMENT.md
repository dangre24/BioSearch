# Releasing BioSearch

## Preview the public demo

Use the README installation steps with Python 3.12.4. From the repository root run

```bash
DATABASE_URL=sqlite:///:memory: python -m pytest -q
BIOSEARCH_DEMO=1 python -m streamlit run app.py --server.maxUploadSize=1
```

Set the demo flag in the process environment before startup. Demo mode skips dotenv and ignores database overrides. Render also triggers this mode automatically. Each session has its own in-memory SQLite database. Visit Research Search and run a keyword search. Verify Analytics reflects those papers and a separate private browser starts empty. Select Custom Sequence Analysis and analyze the example to see 18 residues. Use public examples only. Uploaded data travels to the server. Refreshing can clear your session.

## GitHub release

1. Extract the reviewed snapshot into an empty folder. Keep hidden files including .github and .env.example. Leave out local data, credentials and development history.
2. Initialize a new Git repository in that folder and stage the snapshot. Run `git diff --cached --check`, `git diff --cached --stat` and `python scripts/check_release.py`. Review the actual staged content before committing. The script checks tracked working files for common sensitive paths and credential patterns. It cannot certify the absence of secrets or inspect earlier commits.
3. After approval, commit and push to the intended GitHub repository on main. Check the BioSearch checks workflow on the exact commit. It checks files, installs dependencies, runs offline tests and probes Streamlit on Linux. CI needs no research credentials. A CI scan runs after upload, so always check locally first.

## Render

After approval, create a Blueprint from the reviewed repository using render.yaml. Confirm one free web service, no disks, no workers and no secrets. Review the initial commit's CI result before creating the service. Future deploys wait for checks to pass. Verify /_stcore/health returns ok and repeat both preview checks at the public URL. Check a second browser session starts with no previous analysis. Record the URL in README only after verification. To recover from a bad release, redeploy the last verified commit.

## Storage boundary

The [free Render filesystem](https://render.com/docs/free) is temporary. The demo needs no persistent files. Keep the full workspace on a trusted local machine with backups of data/biosearch.db. Never expose the personal app to anonymous visitors. A hosted personal workspace would require separate access controls, a reviewed change to the Render mode guard and a backup plan. One option for a single instance is a [paid disk](https://render.com/docs/disks) mounted at /var/data with DATABASE_URL set to sqlite:////var/data/biosearch.db. A separate worker cannot share that disk. For multiple services plan a shared managed database and test migrations first.

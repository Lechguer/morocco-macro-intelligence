# Moroccan Macro-Economic Intelligence

An end-to-end ELT pipeline on Morocco's public macroeconomic indicators. It scrapes the monthly and quarterly bulletins published by the Haut-Commissariat au Plan (HCP), loads them into DuckDB, models them with dbt, and serves an analytical dashboard built with Dash.

**The question it answers:** do producer prices (PPI) lead consumer prices (CPI) in Morocco, and by how many months?

> Internship project, not an official HCP product. All data comes from bulletins the HCP publishes openly on its website.

**Stack:** Python · DuckDB · dbt · Dagster · Dash / Plotly · statsmodels · Docker · GitHub Actions

![Inflation page: year-over-year CPI inflation in Morocco](docs/screenshots/inflation.png)

| Inflation by city and product category | Producer → consumer price lag | Causality between indicators |
|---|---|---|
| ![Rankings](docs/screenshots/inflation-rankings.png) | ![Lag analysis](docs/screenshots/lag.png) | ![Causality analysis](docs/screenshots/causality.png) |

---

## Indicators

| Indicator | Meaning | Frequency | Source format |
|---|---|---|---|
| **IPC** | Consumer price index (CPI) | Monthly | `.docx` until July 2026, `.pdf` since |
| **IPPI** | Industrial producer price index (PPI) | Monthly | `.docx`, `.pdf`, one legacy `.doc` |
| **IPI** | Industrial production index | Quarterly | `.docx` until Q1 2026, `.pdf` since |
| **ICE** | Foreign trade unit value indices | Quarterly | `.xlsx` exports |

## Architecture

```mermaid
flowchart LR
    A[HCP website<br/>bulletins .docx / .pdf / .xlsx] -->|scraping/| B[(DuckDB<br/>raw schema<br/>all VARCHAR)]
    B -->|dbt staging| C[Typed & cleaned<br/>views]
    C -->|dbt intermediate| D[Monthly / quarterly<br/>time series]
    D -->|dbt marts| E[mart_inflation<br/>mart_lag<br/>mart_causalite]
    E --> F[Dash app<br/>:8050]
    G[Dagster] -. orchestrates .-> A
    G -. orchestrates .-> C
    G -. refreshes .-> F
```

- **Raw layer (schema-on-read):** every scraped value lands as text, with lineage columns (`_source_url`, `_hash_fichier`, `_date_ingestion`, …) recording where each row comes from.
- **Incremental scraping:** the HCP lists bulletins newest first, so each scraper stops paginating at the first page where every bulletin is already ingested (checked against an ingestion manifest by URL and file hash). A run with nothing new reads one listing page per indicator and finishes in about 15 seconds. `python -m scraping.run --full` forces a complete rescrape.
- **Format changes:** the HCP moved from `.docx` to `.pdf` bulletins in 2026. Each parser detects the format from the file signature and reads both.
- **dbt layers:** `staging` (typing, cleaning, provisional-value flags) → `intermediate` (one row per month or quarter) → `marts` (analysis-ready tables).
- **Dagster:** one asset per indicator, then the dbt models, then the web app refresh.

## Results

On 79 months of data (April 2020 to October 2026):

- The correlation between monthly PPI and CPI changes stays **weak at every lag** from 0 to 12 months (highest r = 0.22, at 5 months).
- A classic **Granger test** on monthly changes finds no significant effect at any lag from 1 to 12 months (all p > 0.09).
- A **Toda-Yamamoto test** on index levels, with the lag order chosen by AIC (12 months), is significant **in both directions** (PPI → CPI p < 0.001, CPI → PPI p = 0.004). With 79 observations, a 12-lag model is close to overfitting, so this does not point to a direction.
- The result is **not robust**: PPI → CPI is significant at the 5% level for 6 of the 12 lag choices, scattered between 4 and 12 months, and CPI → PPI for even more of them.

**Conclusion:** the data shows no robust transmission from producer to consumer prices. A longer history and the official PPI section weights would be needed to settle the question.

The figures come from `analysis/causalite.py`, which reads the DuckDB file after `dbt build` and writes `web/assets/donnees_causalite.json` for the dashboard.

## Getting started

### With Docker (one command)

```bash
docker compose up --build
```

This runs the scraping, then `dbt build`, then starts the dashboard at <http://localhost:8050>. The DuckDB file is written to `./data/`.

### With Dagster (local)

```bash
pip install -r scraping/requirements.txt -r orchestration/requirements.txt -r web/requirements-web.txt
dagster dev -f orchestration/definitions.py
```

Open the Dagster UI, materialize all assets, then run `python web/app.py`.

### Tests

```bash
pip install -r scraping/requirements.txt pytest
pytest                     # parser unit tests, no network needed
cd dbt/hcp && dbt build    # dbt models + data tests (needs a populated database)
```

## Project structure

```
├── scraping/           # One scraper per indicator + shared DuckDB setup
│   ├── common/         #   raw schema, lineage columns, incremental helpers
│   ├── ipc/ ipi/       #   .docx and .pdf bulletins
│   ├── ippi/           #   inventory + loader (.docx, .pdf, one hand-typed .doc)
│   ├── ice/            #   .xlsx download, read, load
│   └── run.py          #   single entry point
├── dbt/hcp/            # dbt project: staging → intermediate → marts, tests
├── orchestration/      # Dagster definitions
├── web/                # Dash app (inflation, lag and causality pages)
├── tests/              # pytest unit tests for the parsers
├── docker-compose.yml  # scraping → dbt → web
└── .github/workflows/  # CI: tests + Docker image builds
```

## Known limitations

- **Missing months:** the CPI series starts in April 2020, after the HCP changed the index base. December figures come inside the HCP's annual bulletin, which the pipeline stores as an annual release, so December is missing from the monthly series and the causality analysis recovers it from the annual bulletin (December 2020 aside). The remaining gaps are interpolated: 10 of the 79 months.
- The **ICE loader** does a full refresh (delete, then reload) instead of an incremental load. This is acceptable because the files are small.
- The **IPPI section C** (manufacturing) is used as a proxy for the overall PPI, until official section weights are available.

## Team

Built during an internship by:

- **Zakaria Lechguer**: IPPI scraper and loader, scraping entry point (`scraping/ippi/`, `scraping/run.py`)
- **Chaimae**: ICE foreign trade indices (`scraping/ice/`)
- **Abdellah**: IPC and IPI scrapers (`scraping/ipc/`, `scraping/ipi/`)

Supervised by **Mme Laila**.

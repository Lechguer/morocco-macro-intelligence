# Architecture

Morocco Macro Intelligence is a batch pipeline. It reads bulletins published by the
Haut-Commissariat au Plan (HCP), stores them unchanged in DuckDB, models them with dbt and
serves them in a Dash dashboard.

![Data architecture](assets/architecture.svg)

## Flow

```mermaid
flowchart LR
    HCP["HCP website<br/>.docx · .pdf · .xlsx"] -->|"Python scrapers<br/>new bulletins only"| RAW[("DuckDB<br/>schema raw<br/>values as text")]
    RAW -->|"dbt staging<br/>4 views"| STG["Typed and cleaned"]
    STG -->|"dbt intermediate<br/>4 views"| INT["One row per<br/>month or quarter"]
    INT -->|"dbt marts<br/>3 tables"| MART["Analysis tables"]
    MART --> APP["Dash · Plotly<br/>:8050"]
    INT --> ANA["analysis/causalite.py<br/>statsmodels"]
    ANA -->|"donnees_causalite.json"| APP

    DAG["Dagster"] -.->|"raw_* assets"| RAW
    DAG -.->|"hcp_dbt_assets"| MART
    DAG -.->|"web_app_refresh"| APP
```

## Components

| Layer | Location | Technology | Role |
|---|---|---|---|
| Source | <https://www.hcp.ma/> | HCP bulletins | IPC, IPPI and IPI as `.docx` (and `.pdf` since 2026), ICE as `.xlsx` |
| Ingestion | `scraping/` | Python, requests, BeautifulSoup, python-docx, pdfplumber, openpyxl | One scraper per indicator, single entry point `python -m scraping.run` |
| Raw storage | `data/hcp.duckdb`, schema `raw` | DuckDB | Values stored as text, with lineage columns and an ingestion manifest |
| Transformation | `dbt/hcp/` | dbt-duckdb | `staging` → `intermediate` → `marts`, with data tests |
| Analytics | `analysis/causalite.py` | pandas, scipy, statsmodels | Lag and causality study, written to `web/assets/donnees_causalite.json` |
| Dashboard | `web/` | Dash, Plotly | 12 pages, interface in French |
| Orchestration | `orchestration/definitions.py` | Dagster, dagster-dbt | Runs ingestion, dbt and the web refresh as assets |
| Delivery | `docker-compose.yml`, `.github/workflows/docker.yml` | Docker, GitHub Actions | One-command run and CI |

See [ingestion.md](ingestion.md), [data-modeling.md](data-modeling.md) and
[data-quality.md](data-quality.md) for each layer.

## Orchestration (Dagster)

`orchestration/definitions.py` declares these assets, run in process:

| Asset | Depends on | Does |
|---|---|---|
| `raw_database_init` | — | Creates the `raw` schema, tables and sequences if missing |
| `raw_ipc`, `raw_ippi`, `raw_ipi`, `raw_ice` | `raw_database_init` | Run the indicator pipeline from `scraping/run.py` |
| `hcp_dbt_assets` | raw assets | `dbt build` on `dbt/hcp/` (a local profile is written to `orchestration/.dbt_profile/`) |
| `web_app_refresh` | dbt assets | Rebuilds the web Docker image and restarts the container on port 8050 |

`analysis/causalite.py` is **not** a Dagster asset. Run it by hand after `dbt build` to refresh
the lag and causality results.

## Docker Compose

`docker compose up --build` starts three services in order. Each waits for the previous one to
finish successfully. All three share the `./data` folder, where the DuckDB file lives.

| Service | Image | Command |
|---|---|---|
| `scraping` | `Dockerfile` (Python 3.13) | `python -m scraping.run` |
| `dbt` | `dbt/hcp/Dockerfile` | `dbt build` with `profiles_docker.yml` |
| `web` | `web/Dockerfile` | `python web/app.py`, published on port 8050 |

## Continuous integration

`.github/workflows/docker.yml` runs on every push to `main`, on pull requests and on demand.

| Job | Checks |
|---|---|
| `tests` | `pytest` on Python 3.13 (parser unit tests, no network) |
| `scraping` | Builds the image, imports the dependencies, runs `python -m scraping.run --dry-run` |
| `dbt` | Builds the image, runs `dbt --version` |
| `web` | Builds the image, imports the Dash app without a database |

CI does not scrape the HCP website and does not run `dbt build`: those need network access and a
populated database.

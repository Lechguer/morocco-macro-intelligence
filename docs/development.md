# Development

## Prerequisites

- Python 3.13
- Docker with Docker Compose, for the one-command run
- Network access to <https://www.hcp.ma/> for scraping

The DuckDB database (`data/hcp.duckdb`) is not committed. A fresh clone has no data until the
pipeline has run once.

## Local setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r scraping/requirements.txt -r orchestration/requirements.txt -r web/requirements-web.txt
```

| File | Used by |
|---|---|
| `scraping/requirements.txt` | Scrapers and loaders (requests, BeautifulSoup, python-docx, pdfplumber, pandas, openpyxl, DuckDB) |
| `orchestration/requirements.txt` | Dagster, dagster-dbt, dbt-core, dbt-duckdb |
| `web/requirements-web.txt` | Dash app and `analysis/causalite.py` (statsmodels) |

## Run the pipeline step by step

```bash
python -m scraping.common.data_lake        # create the raw schema (once)
python -m scraping.run                     # scrape and load new bulletins
cd dbt/hcp && dbt build --profiles-dir ../../orchestration/.dbt_profile && cd ../..
python analysis/causalite.py               # recompute the lag and causality results
python web/app.py                          # dashboard on http://localhost:8050
```

The dbt profile in `orchestration/.dbt_profile/` is written when Dagster loads
`orchestration/definitions.py`. Start Dagster once (below) before the first manual `dbt build`.

Useful scraper options: `--full` forces a complete rescrape, `--dry-run` lists the modules without
running them.

## Run with Dagster

```bash
dagster dev -f orchestration/definitions.py
```

Open the Dagster UI and materialize all assets: database init, the four raw assets, `dbt build`,
then `web_app_refresh` (which needs Docker, as it rebuilds and restarts the web container). Run
`analysis/causalite.py` afterwards if the data changed.

## Run with Docker

```bash
docker compose up --build
```

Services run in order: `scraping` → `dbt` (`dbt build`) → `web` on port 8050. The database is kept
in `./data/` between runs.

## Tests

```bash
pip install -r scraping/requirements.txt pytest
pytest                                      # 30 parser unit tests, no network
cd dbt/hcp && dbt build --profiles-dir ../../orchestration/.dbt_profile   # models + 25 data tests
```

CI (`.github/workflows/docker.yml`) runs pytest and builds the three images on every push to `main`
and on pull requests. See [architecture.md](architecture.md#continuous-integration).

## Project structure

```
├── scraping/             one scraper per indicator
│   ├── common/             raw schema, lineage columns, incremental helpers
│   ├── ipc/  ipi/          .docx and .pdf bulletins
│   ├── ippi/               inventory and loader (.docx, .pdf, one legacy .doc)
│   ├── ice/                .xlsx download, read and load
│   └── run.py              single entry point
├── dbt/hcp/              dbt project: staging → intermediate → marts, with tests
├── analysis/             lag and causality study (writes the dashboard's JSON)
├── orchestration/        Dagster definitions
├── web/                  Dash app
│   ├── components/         theme, layout, UI parts, data access
│   ├── pages/              one file per page
│   └── assets/             CSS, icons, logo, images, analysis results
├── tests/                pytest unit tests for the parsers
├── docs/                 documentation, diagrams and screenshots
├── docker-compose.yml    scraping → dbt → web
└── .github/workflows/    CI
```

## Dashboard

The interface is in French. Main pages:

| Sidebar entry | Pages |
|---|---|
| Vue d'ensemble | Overview: latest yearly change of each indicator, trends, inflation by city and product, main analysis, data status |
| Indicateurs | IPC, IPPI, IPI, ICE: key figures, chart, breakdown, data table, CSV export, sources and limits |
| Data Explorer | Compare up to 6 series as yearly change, period change, index level or base 100 |
| Analyses économiques | Study summaries, lag analysis, causality tests |
| Qualité des données | Coverage, missing periods, dbt results, ingestion history and source files (Pipeline page) |
| À propos | Sources, calculation rules, limits and team |

A search field in the header opens any page or indicator. The design system (colors, components,
Plotly theme) lives in `web/components/theme.py` and `web/assets/*.css`.

## Documentation assets

- `docs/screenshots/` are captures of the running app (1366 × 768 at 2× scale; mobile at 390 × 844).
- `docs/assets/` holds the README hero and diagrams as standalone SVG files. The findings chart, the
  data journey and the hero curve are drawn from the real data (`donnees_causalite.json`, DuckDB).

<div align="center">

<img src="docs/logo.png" alt="Morocco Macro Intelligence" width="420"/>

**Understanding Morocco through data**

A data platform that collects Morocco's official economic bulletins,<br/>
turns them into clean time series and explains them in a web dashboard.

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)
![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)
![Dagster](https://img.shields.io/badge/Dagster-4F43DD)
![Dash](https://img.shields.io/badge/Dash%20%2F%20Plotly-3F4F75?logo=plotly&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

![Morocco Macro Intelligence overview page](docs/screenshots/overview.png)

</div>

> [!NOTE]
> Internship project. The data comes from bulletins published openly by the
> Haut-Commissariat au Plan (HCP). Morocco Macro Intelligence is **not** an official HCP product
> and is not affiliated with the HCP. If a figure differs, the HCP bulletin is right.

---

## In one minute

| | |
|---|---|
| **What it is** | An end-to-end data pipeline (scraping → database → models → dashboard) on four Moroccan economic indicators. |
| **Data** | 177 HCP bulletins (`.docx`, `.pdf`, `.xlsx`) from 2020 to today, refreshed incrementally. |
| **Main question** | Do producer prices (IPPI) lead consumer prices (IPC) in Morocco, and by how many months? |
| **Short answer** | No robust link in the data so far. See [Key findings](#key-findings). |
| **Run it** | `docker compose up --build`, then open <http://localhost:8050>. |

## The four indicators

| Code | What it measures | In plain words | Frequency |
|---|---|---|---|
| **IPC** | Consumer price index | How much household prices change. Its yearly change is the inflation rate. | Monthly |
| **IPPI** | Industrial producer price index | Prices of goods when they leave the factory. Often seen as an early signal for consumer prices. | Monthly |
| **IPI** | Industrial production index | How much the industry produces. | Quarterly |
| **ICE** | Foreign trade unit value indices | Average prices of exported and imported goods. | Quarterly |

## What you can do in the dashboard

The interface is in French. The sidebar has six entries.

| Entry | Pages | What you get |
|---|---|---|
| **Vue d'ensemble** | Overview | The latest yearly change of each indicator, the trends side by side, inflation by city and product, the main analysis and the data status, on one screen. |
| **Indicateurs** | IPC · IPPI · IPI · ICE | One page per indicator: key figures, chart, breakdown by city or branch, data table, CSV export, sources and limits. |
| **Data Explorer** | Explorer | Compare up to 6 series (cities, product groups, branches…) as yearly change, period change, index level or base 100. |
| **Analyses économiques** | Analyses · Corrélations et décalages · Tests de causalité | Each study answered in one sentence, then charts and statistical tests. |
| **Qualité des données** | Qualité · Pipeline | Coverage, missing months, dbt test results, ingestion history, and the source file behind every value. |
| **À propos** | Sources et méthodologie | Where the data comes from, calculation rules, limits and team. |

A search field in the header opens any page or indicator. Each analysis page reads from top to bottom in three levels: **the answer** in one sentence, **the chart** to see it, then **the details** (method, tables, limits) for those who want them.

<table>
  <tr>
    <td width="50%"><b>Indicator page</b><br/><img src="docs/screenshots/indicator.png" alt="IPPI indicator page"/></td>
    <td width="50%"><b>Data Explorer</b><br/><img src="docs/screenshots/explorer.png" alt="Data Explorer"/></td>
  </tr>
  <tr>
    <td><b>Economic analyses</b><br/><img src="docs/screenshots/analyses.png" alt="Economic analyses page"/></td>
    <td><b>Producer → consumer price lag</b><br/><img src="docs/screenshots/lag.png" alt="Lag analysis page"/></td>
  </tr>
  <tr>
    <td><b>Causality tests</b><br/><img src="docs/screenshots/causality.png" alt="Causality tests page"/></td>
    <td><b>Data quality</b><br/><img src="docs/screenshots/quality.png" alt="Data quality page"/></td>
  </tr>
  <tr>
    <td><b>Pipeline and lineage</b><br/><img src="docs/screenshots/pipeline.png" alt="Pipeline page"/></td>
    <td><b>On mobile</b><br/><img src="docs/screenshots/mobile.png" alt="Overview page on a phone" width="220"/></td>
  </tr>
</table>

> The photographs used in the interface are AI-generated illustrations. They are decorative only and show no data.

## Key findings

The question: **when factory prices rise, do shop prices follow a few months later?**

Tested on 79 months of data (April 2020 to October 2026):

1. **Correlation is weak at every lag.** Between 0 and 12 months, the highest correlation between monthly producer and consumer price changes is 0.22 (at 5 months).
2. **The classic Granger test finds nothing.** No lag from 1 to 12 months is significant (all p > 0.09).
3. **The Toda-Yamamoto test is significant, but in both directions** (IPPI → IPC p < 0.001, IPC → IPPI p = 0.004). With 79 observations and 12 lags, this model is close to overfitting, so it does not show a direction.
4. **The result is not robust.** It depends on the number of lags chosen: significant for 6 of the 12 choices, scattered between 4 and 12 months.

**Conclusion:** the data shows no robust transmission from producer to consumer prices. A longer history and the official IPPI weights would be needed to settle the question.

These figures come from [`analysis/causalite.py`](analysis/causalite.py). It reads the database after `dbt build` and writes `web/assets/donnees_causalite.json`, which the dashboard displays.

## How it works

```mermaid
flowchart LR
    A["HCP website<br/>.docx · .pdf · .xlsx"] -->|"scrapers<br/>(new bulletins only)"| B[("DuckDB<br/>raw data, as text")]
    B -->|"dbt staging"| C["Typed and<br/>cleaned"]
    C -->|"dbt intermediate"| D["One row per<br/>month or quarter"]
    D -->|"dbt marts"| E["Analysis<br/>tables"]
    E --> F["Dash dashboard<br/>:8050"]
    G["Dagster"] -.->|orchestrates| A
    G -.-> C
    G -.->|refreshes| F
```

| Step | What happens |
|---|---|
| **1. Collect** | One scraper per indicator reads the HCP listing pages. The HCP lists bulletins newest first, so a scraper stops at the first page where everything is already stored (checked by URL and SHA-256 file hash). A run with nothing new takes about 15 seconds. `python -m scraping.run --full` forces a full rescrape. |
| **2. Store raw** | Every value is saved as text in DuckDB, with its source URL, file name, file hash and ingestion date. Nothing is changed or guessed at this stage. |
| **3. Model** | dbt turns raw text into typed series: `staging` (types, cleaning, provisional flags) → `intermediate` (one row per period) → `marts` (analysis tables). Automatic tests check nulls, duplicates and allowed values. |
| **4. Analyse** | Statistical tests (correlation, Granger, Toda-Yamamoto) in `analysis/`, and live in the dashboard. |
| **5. Show** | A Dash app with a shared design system (colors, components, Plotly theme). Missing months are interpolated and always drawn as **dotted lines**, never hidden. |

The HCP switched from `.docx` to `.pdf` bulletins in 2026. Each parser detects the format from the file signature and reads both.

## Getting started

### Option 1: Docker (one command)

```bash
docker compose up --build
```

This scrapes the bulletins, runs `dbt build`, then starts the dashboard at <http://localhost:8050>. The database is saved in `./data/`.

### Option 2: Dagster (local)

```bash
pip install -r scraping/requirements.txt -r orchestration/requirements.txt -r web/requirements-web.txt
dagster dev -f orchestration/definitions.py
```

In the Dagster UI, materialize all assets. Then:

```bash
python analysis/causalite.py   # recompute the lag and causality results
python web/app.py              # dashboard on http://localhost:8050
```

### Tests

```bash
pip install -r scraping/requirements.txt pytest
pytest                     # parser unit tests, no network needed
cd dbt/hcp && dbt build    # dbt models and data tests (needs a populated database)
```

GitHub Actions runs the tests and builds the Docker images on every push.

## Project structure

```
├── scraping/           One scraper per indicator
│   ├── common/           raw schema, lineage columns, incremental helpers
│   ├── ipc/  ipi/        .docx and .pdf bulletins
│   ├── ippi/             inventory and loader (.docx, .pdf, one legacy .doc)
│   ├── ice/              .xlsx download and load
│   └── run.py            single entry point
├── dbt/hcp/            dbt project: staging → intermediate → marts, with tests
├── analysis/           lag and causality study (writes the dashboard's JSON)
├── orchestration/      Dagster definitions
├── web/                Dash app
│   ├── components/       design system: theme, layout, UI parts, data access
│   ├── pages/            one file per page
│   └── assets/           CSS tokens and styles, icons
├── tests/              pytest unit tests for the parsers
├── docker-compose.yml  scraping → dbt → web
└── .github/workflows/  CI
```

## Known limitations

- **Short history.** Series start in 2020 (2022 for the IPI), so the statistical tests rely on few observations.
- **Missing months.** The IPC series starts in April 2020, after the HCP changed the index base. December figures are only in the HCP's annual bulletin; they are recovered from it (except December 2020). The remaining gaps, 10 of 79 months, are interpolated and shown dotted.
- **Quarterly IPC at the start of 2020.** The quarterly table used by the causality page mixes the old and new IPC bases in Q1 2020, which creates an artificial drop on its chart. Treat quarterly results that include 2020 with care.
- **IPPI proxy.** Section C (manufacturing) stands for the overall IPPI, because the official section weights are not in the bulletins.
- **IPI average.** The aggregated IPI is a simple average of branches, for the same reason.
- **No seasonal adjustment** on quarterly series.
- **ICE loader** does a full reload instead of an incremental one. The files are small, so this is acceptable.

## Team

Built during an internship by:

| Member | Contribution |
|---|---|
| **Zakaria Lechguer** | IPPI scraper and loader, scraping entry point (`scraping/ippi/`, `scraping/run.py`) |
| **Chaimae** | ICE foreign trade indices (`scraping/ice/`) |
| **Abdellah** | IPC and IPI scrapers (`scraping/ipc/`, `scraping/ipi/`) |

Supervised by **Mme Laila**.

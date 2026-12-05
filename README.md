<p align="center">
  <img src="docs/assets/hero.svg" alt="Morocco Macro Intelligence. Data engineering case study: from raw economic bulletins to actionable insights." width="100%"/>
</p>

<p align="center">
  <a href="#project-overview">Overview</a> ·
  <a href="#system-architecture">Architecture</a> ·
  <a href="#data-journey">Data journey</a> ·
  <a href="#economic-findings">Findings</a> ·
  <a href="#quick-start">Quick start</a>
</p>

## Technology stack

<p>
  <img src="https://img.shields.io/badge/Python-3.13-0F1B2D?logo=python&logoColor=white" alt="Python 3.13"/>
  <img src="https://img.shields.io/badge/DuckDB-0F1B2D?logo=duckdb&logoColor=white" alt="DuckDB"/>
  <img src="https://img.shields.io/badge/dbt-0F1B2D?logo=dbt&logoColor=white" alt="dbt"/>
  <img src="https://img.shields.io/badge/Dagster-0F1B2D" alt="Dagster"/>
  <img src="https://img.shields.io/badge/Dash-0F1B2D?logo=plotly&logoColor=white" alt="Dash"/>
  <img src="https://img.shields.io/badge/Plotly-0F1B2D?logo=plotly&logoColor=white" alt="Plotly"/>
  <img src="https://img.shields.io/badge/statsmodels-0F1B2D" alt="statsmodels"/>
  <img src="https://img.shields.io/badge/Docker-0F1B2D?logo=docker&logoColor=white" alt="Docker"/>
  <img src="https://img.shields.io/badge/GitHub%20Actions-0F1B2D?logo=githubactions&logoColor=white" alt="GitHub Actions"/>
</p>

## Project overview

Morocco's official indicators are published by the Haut-Commissariat au Plan (HCP) as separate
Word, PDF and Excel bulletins. This project turns them into tested, traceable time series.

![Problem: fragmented HCP bulletins. Solution: automated, traceable pipeline. Outcome: analysis-ready series and a 12-page dashboard.](docs/assets/project-overview.svg)

## Dashboard

![Overview page of the dashboard: latest yearly change of the four indicators, trends, inflation by city and data status](docs/screenshots/overview.png)

Interface in French, 12 pages. More captures in [`docs/screenshots/`](docs/screenshots/).

## Data coverage

| Indicator | Official title (HCP) | Frequency | Coverage |
|---|---|---|---|
| **IPC** | Indice des prix à la consommation | Monthly | Apr 2020 – Oct 2026 |
| **IPPI** | Indice des prix à la production industrielle, énergétique et minière | Monthly | Jan 2020 – Oct 2026 |
| **IPI** | Indice de la production industrielle, énergétique et minière | Quarterly | Q2 2022 – Q2 2026 |
| **ICE** | Indices du commerce extérieur (valeurs unitaires) | Quarterly | Q1 2020 – Q2 2026 |

177 public bulletins from [hcp.ma](https://www.hcp.ma/). Details in [data quality](docs/data-quality.md).

## System architecture

![System architecture: HCP website, Python ingestion, DuckDB with raw, staging, intermediate and mart layers built by dbt, analytics and Dash dashboard, orchestrated by Dagster, with pytest, dbt tests, Docker Compose and GitHub Actions](docs/assets/architecture.svg)

Dagster runs ingestion, `dbt build` and the web refresh. The analysis script is run by hand.
→ [Architecture](docs/architecture.md)

## Data journey

![Journey of the national IPC for March 2026: bulletin file, parsed text rows, raw DuckDB rows with lineage, typed dbt row, indicator of +0.9 % year on year, dashboard chart](docs/assets/data-journey.svg)

→ [Ingestion](docs/ingestion.md)

## Data modeling

![dbt lineage from raw tables through staging and intermediate models to the marts mart_lag, mart_inflation and mart_causalite](docs/assets/data-modeling.svg)

→ [Data modeling](docs/data-modeling.md) · [dbt project](dbt/hcp/README.md)

## Engineering highlights

![Eight engineering highlights: incremental ingestion, multi-format parsing, schema changes, data quality, data lineage, orchestration, reproducibility and automated testing](docs/assets/engineering-highlights.svg)

Exception: the ICE loader reloads its table in full on every run.

## Economic findings

![Economic findings: correlation max 0.22 at 5 months, Granger significant at 0 of 12 lags, Toda-Yamamoto significant in both directions and at 6 of 12 lag choices](docs/assets/economic-findings.svg)

**Can producer prices anticipate consumer inflation?** Not robustly. Over 79 months, Granger
finds nothing and Toda-Yamamoto is significant in both directions, for only 6 of 12 lag choices.
→ [Methodology](docs/methodology.md) · [Limitations](docs/limitations.md)

## Quick start

Requires Docker and network access to hcp.ma.

```bash
git clone https://github.com/Lechguer/morocco-macro-intelligence.git
cd morocco-macro-intelligence
docker compose up --build
```

This scrapes the bulletins, runs `dbt build`, then serves the dashboard at
<http://localhost:8050>. Local setup, Dagster and tests: [development guide](docs/development.md).

## Documentation and contributors

| Document | Content |
|---|---|
| [Architecture](docs/architecture.md) | Components, Dagster assets, Docker, CI |
| [Ingestion](docs/ingestion.md) | Scrapers, raw schema, lineage, incremental logic |
| [Data modeling](docs/data-modeling.md) | dbt layers and modeling choices |
| [Data quality](docs/data-quality.md) | Tests, coverage, missing values |
| [Methodology](docs/methodology.md) | Lag and causality study |
| [Limitations](docs/limitations.md) | Known limits |
| [Development](docs/development.md) | Setup, commands, structure |

| Contributor | Responsibility |
|---|---|
| **Zakaria Lechguer** | IPPI scraper and loader, scraping entry point |
| **Chaimae** | ICE foreign trade indices |
| **Abdellah** | IPC and IPI scrapers |

Internship project supervised by **Mme Laila**.

> [!NOTE]
> Independent project, not affiliated with the HCP. It uses public HCP data; if a figure differs,
> the HCP bulletin is right. Photographs in the interface are AI-generated decorative illustrations.

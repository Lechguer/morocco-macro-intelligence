<p align="center">
  <img src="docs/assets/banner.svg" alt="Morocco Macro Intelligence: from raw economic bulletins to actionable insights. End-to-end data engineering project." width="100%"/>
</p>

<p align="center">
An end-to-end data engineering platform that transforms Moroccan macroeconomic publications<br/>
into structured, reliable and actionable data.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.13-0F1B2D?logo=python&logoColor=white" alt="Python 3.13"/>
  <img src="https://img.shields.io/badge/DuckDB-0F1B2D?logo=duckdb&logoColor=white" alt="DuckDB"/>
  <img src="https://img.shields.io/badge/dbt-0F1B2D?logo=dbt&logoColor=white" alt="dbt"/>
  <img src="https://img.shields.io/badge/Dagster-0F1B2D" alt="Dagster"/>
  <img src="https://img.shields.io/badge/Dash-0F1B2D?logo=plotly&logoColor=white" alt="Dash"/>
  <img src="https://img.shields.io/badge/Plotly-0F1B2D?logo=plotly&logoColor=white" alt="Plotly"/>
  <img src="https://img.shields.io/badge/Docker-0F1B2D?logo=docker&logoColor=white" alt="Docker"/>
  <img src="https://img.shields.io/badge/GitHub%20Actions-0F1B2D?logo=githubactions&logoColor=white" alt="GitHub Actions"/>
</p>

<p align="center">
  <a href="#overview">Overview</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#dashboard">Dashboard</a> ·
  <a href="#findings">Findings</a> ·
  <a href="#quick-start">Quick Start</a>
</p>

## Overview

**The problem.** Morocco's official economic indicators are published by the Haut-Commissariat au
Plan (HCP) as separate Word, PDF and Excel bulletins. They are hard to compare over time.

**The solution.** A pipeline that collects every bulletin since 2020, keeps the source of every
value, models clean time series with dbt and explains them in an interactive dashboard.

**Research question.** Can producer price movements anticipate consumer inflation in Morocco?

## Dashboard

![Overview page: latest yearly change of the four indicators, trends, inflation by city and data status](docs/screenshots/overview.png)

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/explorer.png" alt="Data Explorer comparing several series"/><br/><sub><b>Data Explorer</b>: compare up to 6 series</sub></td>
    <td width="50%"><img src="docs/screenshots/lag.png" alt="Lag analysis between producer and consumer prices"/><br/><sub><b>Analysis</b>: producer → consumer price lag</sub></td>
  </tr>
</table>

Interface in French. More captures in [`docs/screenshots/`](docs/screenshots/).

## Data coverage

| Indicator | Official title (HCP) | Frequency | Coverage |
|---|---|---|---|
| **IPC** | Indice des prix à la consommation | Monthly | Apr 2020 – Oct 2026 |
| **IPPI** | Indice des prix à la production industrielle, énergétique et minière | Monthly | Jan 2020 – Oct 2026 |
| **IPI** | Indice de la production industrielle, énergétique et minière | Quarterly | Q2 2022 – Q2 2026 |
| **ICE** | Indices du commerce extérieur (valeurs unitaires à l'exportation et à l'importation) | Quarterly | Q1 2020 – Q2 2026 |

177 bulletins ingested, all public, from [hcp.ma](https://www.hcp.ma/).

## Architecture

![Data architecture: HCP bulletins, Python scrapers, DuckDB raw storage, dbt staging, intermediate and marts, statsmodels analytics, Dash dashboard, orchestrated by Dagster](docs/assets/architecture.svg)

![Lifecycle of one real value, the national IPC for March 2026, from bulletin to dashboard](docs/assets/data-lifecycle.svg)

## Engineering highlights

| Challenge | Engineering solution |
|---|---|
| Bulletins in `.docx`, `.pdf` (since 2026), `.xlsx` and one legacy `.doc` | Format detected from the file signature; one reader per format |
| Rescraping everything is slow and loads the source | Incremental runs from an ingestion manifest; paging stops at the first fully known page; failed files are retried. *Exception: ICE is fully reloaded each run* |
| Every figure must be traceable | Six lineage columns on every raw row: URL, file, SHA-256 hash, format, period, ingestion time |
| Decimal commas, provisional markers, label variants | Raw values stored as text; typing and cleaning happen in dbt |
| One IPC bulletin mixes monthly and yearly changes | `int_ipc_mensuel` merges the two tables into one row per month |
| Missing months | Decembers recovered from annual bulletins; remaining gaps interpolated, flagged and drawn dotted |
| Lags across gaps | IPPI shifted on the full calendar before joining the IPC |
| Reproducibility | Dagster assets, Docker Compose, 30 parser tests, 25 dbt tests, CI image builds |

## Findings

| | |
|---|---|
| **Question** | Do producer prices (IPPI) lead consumer prices (IPC)? |
| **Data** | 79 months, April 2020 – October 2026 (10 IPC months interpolated) |
| **Correlation** | Weak at every lag from 0 to 12 months (max 0.22 at 5 months) |
| **Granger** | Not significant at any lag (all p > 0.09) |
| **Toda-Yamamoto** | Significant in both directions; significant for only 6 of 12 lag choices |
| **Conclusion** | No robust transmission from producer to consumer prices so far |
| **Limits** | Short history, IPPI proxied by manufacturing, correlation is not causation |

![Correlation by lag and causality test p-values, from analysis/causalite.py](docs/assets/findings.svg)

Full method: [docs/methodology.md](docs/methodology.md).

## Quick start

Requires Docker and network access to hcp.ma.

```bash
git clone https://github.com/Lechguer/morocco-macro-intelligence.git
cd morocco-macro-intelligence
docker compose up --build
```

This scrapes the bulletins, runs `dbt build`, then serves the dashboard at
<http://localhost:8050>. The database is kept in `./data/`. Local setup, Dagster and tests:
[docs/development.md](docs/development.md).

## Documentation

| Document | Content |
|---|---|
| [Architecture](docs/architecture.md) | Components, Dagster assets, Docker, CI, Mermaid diagram |
| [Ingestion](docs/ingestion.md) | Scrapers, raw schema, lineage, incremental logic, formats |
| [Data modeling](docs/data-modeling.md) | dbt layers, models and modeling choices ([dbt project](dbt/hcp/README.md)) |
| [Data quality](docs/data-quality.md) | Tests, coverage, missing values, one value end to end |
| [Methodology](docs/methodology.md) | Lag and causality study |
| [Limitations](docs/limitations.md) | Known limits of data and pipeline |
| [Development](docs/development.md) | Setup, commands, project structure |

## Contributors

| Contributor | Responsibility |
|---|---|
| **Zakaria Lechguer** | IPPI scraper and loader, scraping entry point |
| **Chaimae** | ICE foreign trade indices |
| **Abdellah** | IPC and IPI scrapers |

Internship project supervised by **Mme Laila**.

> [!NOTE]
> Independent project, not affiliated with the HCP. It uses public HCP data; if a figure differs,
> the HCP bulletin is right. Photographs in the interface are AI-generated decorative illustrations.

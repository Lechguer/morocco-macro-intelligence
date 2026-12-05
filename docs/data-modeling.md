# Data modeling

The dbt project lives in [`dbt/hcp/`](../dbt/hcp/README.md). It turns the raw text tables into
typed time series and analysis tables, inside the same DuckDB file.

![dbt layers and lineage](assets/data-modeling.svg)

## Layers

| Layer | Schema | Materialization | Purpose |
|---|---|---|---|
| Staging | `raw_staging` | view | Cast text to numbers (decimal comma → dot, `TRY_CAST`), clean labels, flag provisional values |
| Intermediate | `raw` | view | One row per month or quarter, ready for time series work |
| Marts | `raw_mart` | table | Tables read by the dashboard and the analysis |

## Lineage

```mermaid
flowchart LR
    raw_ipc --> stg_ipc
    raw_ipc --> int_ipc_mensuel
    raw_ippi --> stg_ippi --> int_ippi_mensuel
    raw_ipi --> stg_ipi --> int_ipi_trimestriel
    raw_ice --> stg_ice
    stg_ipc --> int_ipc_national
    stg_ipc --> mart_inflation
    int_ipc_mensuel --> mart_lag
    int_ippi_mensuel --> mart_lag
    int_ipc_national --> mart_causalite
    int_ippi_mensuel --> mart_causalite
    int_ipi_trimestriel --> mart_causalite
    stg_ice --> mart_causalite
```

## Models

| Model | Grain | Notes |
|---|---|---|
| `stg_ipc` | period × division × city | Normalizes division and city labels, keeps one row per key |
| `stg_ippi` | month × section or branch | Typed indices and variations |
| `stg_ipi` | quarter × branch | Typed indices and variations |
| `stg_ice` | quarter × flow × product group | Export and import unit value indices |
| `int_ipc_mensuel` | month | National IPC from April 2020. Reads `raw_ipc` directly (see below) |
| `int_ipc_national` | period × division | National IPC per division |
| `int_ippi_mensuel` | month | Section C (manufacturing excluding oil refining), used as the IPPI |
| `int_ipi_trimestriel` | quarter | Simple mean of the published branch indices |
| `mart_lag` | month | IPC next to IPPI and IPPI lagged 1 to 6 calendar months |
| `mart_causalite` | quarter | IPC and IPPI averaged by quarter, joined with IPI and ICE export |
| `mart_inflation` | period × level | IPC with yearly inflation and an inflation regime label |

### Modeling choices worth knowing

- **Two rows per bulletin for the national IPC.** Each IPC bulletin has a monthly table (change
  on one month) and a cumulative table (change on one year). `int_ipc_mensuel` merges them into one
  row per month and takes each change from the right table. In January only the cumulative table
  exists, and it covers one month. The model reads `raw_ipc` because `stg_ipc` currently drops the
  national "Ensemble" row it needs.
- **Lags on the full calendar.** `mart_lag` shifts the IPPI series *before* joining it with the
  IPC, so "lag k" always means k calendar months, even when IPC months are missing.
- **IPPI proxy.** The bulletins have no overall IPPI line and no section weights. Section C is the
  closest to consumer goods and is used as the IPPI.
- **IPI average.** Official branch weights are not in the bulletins, so the aggregate is an
  unweighted mean.

A worked example, from one bulletin to the dashboard, is in
[data-quality.md](data-quality.md#one-value-end-to-end).

## Running dbt

```bash
cd dbt/hcp
dbt build --profiles-dir ../../orchestration/.dbt_profile
```

The local profile is written by `orchestration/definitions.py` when Dagster loads. In Docker, the
image uses `profiles_docker.yml`. `dbt build` runs the 11 models and their 25 data tests.

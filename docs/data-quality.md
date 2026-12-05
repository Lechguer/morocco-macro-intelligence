# Data quality

Quality checks run at every layer, and the dashboard shows their results on the
**Qualité des données** and **Pipeline** pages.

## Checks by layer

| Layer | Check | Where |
|---|---|---|
| Ingestion | Parser unit tests (30 cases, `.docx`, `.pdf`, `.xlsx`) | `tests/test_parsers.py`, run in CI |
| Ingestion | Manifest with status per file; failed files are retried | `raw._manifeste_ingestion` |
| Ingestion | SHA-256 hash of every file, stored on every row | `_hash_fichier` |
| dbt | `not_null`, `unique`, `accepted_values` on staging, intermediate and mart columns | `_models.yml`, `_marts__models.yml` |
| dbt | Singular test: one row per quarter in `mart_causalite` | `tests/assert_mart_causalite_un_trimestre_par_ligne.sql` |
| Dashboard | Coverage, missing periods, freshness and dbt results read from real metadata | `web/components/data.py` |

Last local `dbt build`: 11 models, 25 tests, all passing (`dbt/hcp/target/run_results.json`, read
by the dashboard).

## Coverage

| Series | Frequency | Period | Expected | Observed | Interpolated |
|---|---|---|---|---|---|
| IPC | Monthly | Apr 2020 – Oct 2026 | 79 | 69 | 10 |
| IPPI | Monthly | Jan 2020 – Oct 2026 | 82 | 82 | 0 |
| IPI | Quarterly | Q2 2022 – Q2 2026 | 17 | 17 | 0 |
| ICE export / import | Quarterly | Q1 2020 – Q2 2026 | 26 each | 26 each | 0 |

Overall completeness: 95.7 %. Figures as computed by the dashboard on the current database.

## Missing values

- **IPC Decembers.** The HCP publishes December inside its annual bulletin. The December index is
  taken from that bulletin. December 2020 is not available.
- **Remaining gaps.** Months without a collected bulletin are filled by log-linear interpolation
  between observed neighbours, only inside the series (never extrapolated).
- **Always visible.** Interpolated values carry the status `interpolé`. Charts draw them as a
  dotted line, the hover label says "(interpolé)", and the latest KPI value always uses the last
  *observed* month.

## Freshness

The header shows the date of the last successful ingestion. A series counts as late when its last
period is older than 100 days (monthly) or 280 days (quarterly).

## One value end to end

![Data lifecycle of the national IPC for March 2026](assets/data-lifecycle.svg)

| Step | Real content |
|---|---|
| Source | HCP article for the IPC of March 2026, file `IPC_Mars 2026_Fr.docx`, format detected as `docx` |
| Parsing | Two "Ensemble" rows: monthly table `121.0` / `1.2`, cumulative table `121.0` / `0.9` / `119.9` |
| Raw | `raw.raw_ipc`, every value as text, with URL, file name, SHA-256 hash, format, period and ingestion time |
| Normalization | `int_ipc_mensuel`: `Mars-2026` → `2026-03-01`, index 121.0, +1.2 % on a month, +0.9 % on a year |
| Validation | `mart_lag` tests (`mois` unique and not null, `indice_ipc` not null) |
| Dashboard | Solid line for observed months, dotted for interpolated ones; the Pipeline page lists the source file |

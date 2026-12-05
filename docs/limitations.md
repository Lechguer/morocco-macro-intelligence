# Known limitations

## Data

- **Short history.** Series start in 2020 (Q2 2022 for the IPI), so statistical tests rely on few
  observations: 79 months for IPC–IPPI, about 23 quarters for the quarterly table.
- **Missing IPC months.** The IPC series starts in April 2020, after the HCP changed the index base.
  December figures are only in the annual bulletin and are recovered from it, except December 2020.
  The remaining gaps, 10 of 79 months, are interpolated and always shown dotted.
- **Quarterly IPC at the start of 2020.** The quarterly table `mart_causalite` mixes the old and new
  IPC bases in Q1 2020, which creates an artificial drop on the causality page chart. Treat
  quarterly results that include 2020 with care.
- **IPPI proxy.** Section C (manufacturing excluding oil refining) stands for the IPPI, because the
  bulletins have no overall line and no section weights.
- **IPI average.** The aggregated IPI is an unweighted mean of branches, for the same reason. Its
  base year is not given in the collected data.
- **No seasonal adjustment** on quarterly series. Compare a quarter with the same quarter of the
  previous year.
- **Provisional values.** The most recent IPPI values can be provisional and revised the next month.
- **ICE unit values** reflect both prices and the mix of goods traded.

## Pipeline

- **ICE full refresh.** The ICE loader deletes and reloads its table on every run instead of
  loading only new data. The files are small, so this is acceptable.
- **One hand-copied bulletin.** IPPI January 2023 was published as a legacy `.doc` file. Its rows
  were copied by hand into `scraping/ippi/charger_janvier_2023.py`.
- **`int_ipc_mensuel` reads raw data.** It bypasses `stg_ipc`, which currently drops the national
  row it needs.
- **The analysis is not orchestrated.** `analysis/causalite.py` must be run by hand after
  `dbt build`; Dagster does not run it.
- **CI scope.** CI tests the parsers and builds the images. It does not scrape the HCP website or
  run `dbt build`.
- **Layout changes at the source.** A new bulletin layout at the HCP can break a parser. The
  IPC and IPI scrapers mark such a file as failed in the manifest, so it is retried on the next run.

## Scope

- This is an independent internship project, not an official HCP product. If a figure differs,
  the HCP bulletin is right.
- The photographs in the interface are AI-generated decorative illustrations. They show no data.

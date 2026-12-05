# Ingestion

The `scraping/` package collects HCP bulletins and loads them, unchanged, into the `raw` schema of
`data/hcp.duckdb`.

## Entry point

```bash
python -m scraping.run              # incremental: only bulletins not ingested yet
python -m scraping.run --full       # force a full rescrape (sets HCP_FULL_REFRESH=1)
python -m scraping.run --dry-run    # list the modules that would run, run nothing
```

`scraping/run.py` runs one pipeline per indicator. Each pipeline is an ordered list of modules,
started as subprocesses:

| Indicator | Modules | Source files |
|---|---|---|
| IPPI | `ippi_scraper` (inventory) → `ippi_loader` | `.docx`, `.pdf`, one legacy `.doc` |
| IPC | `ipc_scraper` | `.docx`, `.pdf` |
| IPI | `ipi_scraper` | `.docx`, `.pdf` |
| ICE | `ice_downloader` → `excel_ice_reader` → `loader` | `.xlsx` |

The raw schema is created by `scraping/common/data_lake.py` (`python -m scraping.common.data_lake`,
or the Dagster asset `raw_database_init`).

## Raw tables

| Table | Content |
|---|---|
| `raw.raw_ipc` | IPC by period, division and city |
| `raw.raw_ippi` | IPPI by period and industrial section or branch |
| `raw.raw_ipi` | IPI by quarter and branch |
| `raw.raw_ice` | ICE unit value indices by quarter, flow and product group |
| `raw._manifeste_ingestion` | One row per ingested file: indicator, URL, file, format, period, rows, status, date |

Every economic value is stored as `VARCHAR`, exactly as read (French decimal commas, provisional
markers such as `*`). Typing happens later, in dbt.

Every raw row also carries six lineage columns:

| Column | Meaning |
|---|---|
| `_source_url` | Page or file the row comes from |
| `_source_fichier` | File name |
| `_hash_fichier` | SHA-256 hash of the file |
| `_format_source` | `docx`, `pdf`, `doc` or `xlsx` |
| `_periode_publication` | Period of the bulletin |
| `_date_ingestion` | When the row was loaded |

## Incremental runs

- The HCP lists bulletins newest first. The IPC, IPI and IPPI scrapers stop paging as soon as a
  listing page holds only bulletins already known.
- A bulletin is "known" when the manifest has it with `statut = 'succes'`
  (`url_deja_traitee` in `data_lake.py`). A file that failed is retried on the next run.
- Bulletins older than 2020 (`ANNEE_MIN = 2020`) are skipped.
- `--full` ignores the manifest and rescrapes everything.

**Exception: ICE.** `scraping/ice/loader.py` deletes and reloads the whole ICE table on every run
(full refresh). The ICE files are small, so this is acceptable, but this step is not incremental
like the three others. The ICE downloader compares a SHA-256 fingerprint of the workbook data that
ignores `.xlsx` metadata, so a re-saved file with the same figures is not seen as new.

## File formats

The HCP switched IPC, IPI and IPPI bulletins from `.docx` to `.pdf` in 2026. The parsers read the
first bytes of each file (its signature) to choose the reader, so both formats go through the same
pipeline:

- `.docx`: tables read with `python-docx`;
- `.pdf`: tables and multi-line labels read with `pdfplumber`;
- `.xlsx`: ICE workbooks read with `openpyxl` / pandas.

One IPPI bulletin (January 2023) was published as an old Word `.doc` (OLE) file that python-docx
cannot open. Its 31 rows were copied by hand into `scraping/ippi/charger_janvier_2023.py`, and the
loader uses them when it meets that file.

Files ingested so far, by format (manifest): 164 `.docx`, 6 `.pdf`, 6 `.xlsx`, 1 `.doc`
(177 bulletins: IPC 72, IPPI 82, IPI 17, ICE 6).

## Tests

`tests/test_parsers.py` holds 30 pytest cases on the parsers, using small in-memory documents. No
network is needed. They cover frequency and quarter detection from titles, file name filters, the
`.xlsx` fingerprint, `.docx` tables and multi-line `.pdf` tables.

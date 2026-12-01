# ECB Exchange Rates Pipeline

A data pipeline that collects daily euro exchange rates from the **European Central Bank (ECB) API**, loads them into a **DuckDB** database and analyses them with **SQL**.

> Personal project built to learn data engineering on real financial data.
> Status: **V1 in progress** (see [Roadmap](#roadmap)).

## Tech stack

Python · pandas · requests · DuckDB · SQL · Git

## Architecture

```mermaid
flowchart LR
    A[ECB Data Portal API] -->|fetch_ecb.py| B[(Raw CSV<br/>data/raw/)]
    B -->|load_to_duckdb.py| C[(DuckDB<br/>raw_exchange_rates)]
    C -->|run_query.py + sql/*.sql| D[Analysis results]
```

| Step | Script | What it does |
|------|--------|--------------|
| Extract | `src/fetch_ecb.py` | Calls the ECB API (`EXR` dataset) for daily EUR→USD, GBP and JPY reference rates since 2024 and keeps only the useful columns. |
| Load | `src/load_to_duckdb.py` | Loads the raw CSV into a local DuckDB table. Safe to re-run (`CREATE OR REPLACE`). |
| Analyse | `src/run_query.py` | Runs any SQL file from `sql/` and prints the result. |

## Project structure

```
ecb-rates-pipeline/
├── src/                 # Python scripts (extract, load, query runner)
├── sql/                 # Analytical SQL queries
├── data/                # Generated locally, not versioned
├── requirements.txt
└── README.md
```

## Getting started

Requirements: Python 3.12+ and Git. No API key is needed.

```bash
git clone https://github.com/Yoannlcf/ecb-rates-pipeline.git
cd ecb-rates-pipeline

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

python src/fetch_ecb.py          # 1. download the data
python src/load_to_duckdb.py     # 2. load it into DuckDB
python src/run_query.py sql/01_overview.sql   # 3. run a query
```

## SQL analyses

| File | Question answered | SQL concepts |
|------|-------------------|--------------|
| `01_overview.sql` | How many days, which period and what average rate per currency? | `GROUP BY`, aggregates |
| `02_monthly_average.sql` | What is the monthly average EUR/USD rate? | `WHERE`, date formatting |
| `03_biggest_daily_moves.sql` | What were the largest one-day moves? | CTE, window function `LAG` |
| `04_yearly_range.sql` | How much did each currency move within each year? | Multi-column `GROUP BY`, relative change |

Example output of `03_biggest_daily_moves.sql`:

```
┌────────────┬──────────┬───────────┬────────┬────────────┐
│    date    │ currency │ prev_rate │  rate  │ pct_change │
├────────────┼──────────┼───────────┼────────┼────────────┤
│ 2024-08-05 │ JPY      │    161.37 │ 155.98 │      -3.34 │
│ 2024-07-31 │ JPY      │    167.61 │ 162.76 │      -2.89 │
│ 2025-04-03 │ USD      │    1.0803 │ 1.1097 │       2.72 │
│ 2025-04-11 │ USD      │    1.1082 │ 1.1346 │       2.38 │
│ 2025-03-05 │ JPY      │     156.5 │ 160.09 │       2.29 │
└────────────┴──────────┴───────────┴────────┴────────────┘
```

## Key findings

Rates are expressed as units of foreign currency per 1 euro: a falling rate means the foreign currency got stronger.

- **August 2024 yen carry-trade unwind.** The two largest daily moves in the dataset are on the yen: -2.89% on 31 July 2024, the day the Bank of Japan raised rates, then -3.34% on 5 August 2024, when investors rushed to close positions financed in cheap yen.
- TODO
- TODO

## Roadmap

- [x] Extract daily exchange rates from the ECB API
- [x] Load into DuckDB and write first SQL analyses
- [ ] Data quality checks (missing days, duplicates, outliers)
- [ ] Add interest rates (ECB key rates)
- [ ] Streamlit dashboard
- [ ] V2: Docker, dbt models, Prefect orchestration, automated tests

## Data source

Exchange rates: [ECB Data Portal](https://data.ecb.europa.eu/) – European Central Bank, `EXR` dataset (euro foreign exchange reference rates).

## Author

**Yoann Lehong Cheffson** – Engineering student at EFREI Paris, looking for a data engineering apprenticeship (September 2027).
[GitHub](https://github.com/Yoannlcf)

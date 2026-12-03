# ECB Exchange Rates Pipeline

A data pipeline that collects daily euro exchange rates from the **European Central Bank (ECB) API**, loads them into a **DuckDB** database, checks their quality and analyses them with **SQL**.

> Personal project built to learn data engineering on real financial data.
> Status: **V1 in progress** (see [Roadmap](#roadmap)).

## Tech stack

Python · pandas · requests · DuckDB · SQL · Git

## Architecture

```mermaid
flowchart LR
    A[ECB Data Portal API] -->|fetch_ecb.py| B[(Raw CSV<br/>data/raw/)]
    B -->|load_to_duckdb.py| C[(DuckDB<br/>raw_exchange_rates)]
    C -->|run_checks.py + sql/checks/*.sql| E{Data quality checks}
    C -->|run_query.py + sql/*.sql| D[Analysis results]
```

| Step | Script | What it does |
|------|--------|--------------|
| Extract | `src/fetch_ecb.py` | Calls the ECB API (`EXR` dataset) for daily EUR→USD, GBP, JPY and CHF reference rates since 2024 and keeps only the useful columns. |
| Load | `src/load_to_duckdb.py` | Loads the raw CSV into a local DuckDB table. Safe to re-run (`CREATE OR REPLACE`). |
| Check | `src/run_checks.py` | Runs the data quality checks in `sql/checks/` (duplicates, nulls, gaps, outliers, freshness). Exits with an error if one fails. |
| Analyse | `src/run_query.py` | Runs any SQL file from `sql/` and prints the result. |

## Project structure

```
ecb-rates-pipeline/
├── src/                 # Python scripts (extract, load, checks, query runner)
├── sql/                 # Analytical SQL queries
│   └── checks/          # Data quality checks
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
python src/run_checks.py         # 3. check data quality
python src/run_query.py sql/01_overview.sql   # 4. run a query
```

## Data quality checks

Each check is a SQL query that returns the **problematic rows**: 0 rows means the check passes. This is the same convention as dbt tests. The checks are written for any currency, so adding a new one (CHF) required no change to them.

| File | What it checks |
|------|----------------|
| `01_no_duplicates.sql` | Only one rate per currency and per day |
| `02_no_nulls.sql` | No missing date, currency or rate |
| `03_positive_rates.sql` | Every rate is strictly positive |
| `04_no_missing_days.sql` | No gap longer than 5 days between two observations (weekends and ECB holidays such as Easter are allowed) |
| `05_no_extreme_moves.sql` | No daily move above 5% (the largest real move in the dataset is 3.34%) |
| `06_data_is_fresh.sql` | The latest observation is less than 5 days old |

```
PASS  01_no_duplicates.sql
PASS  02_no_nulls.sql
PASS  03_positive_rates.sql
PASS  04_no_missing_days.sql
PASS  05_no_extreme_moves.sql
PASS  06_data_is_fresh.sql

6/6 checks passed
```

## SQL analyses

| File | Question answered | SQL concepts |
|------|-------------------|--------------|
| `01_overview.sql` | How many days, which period and what average rate per currency? | `GROUP BY`, aggregates |
| `02_monthly_average.sql` | What is the monthly average EUR/USD rate? | `WHERE`, date formatting |
| `03_biggest_daily_moves.sql` | What were the largest one-day moves? | CTE, window function `LAG` |
| `04_yearly_range.sql` | How much did each currency move within each year? | Multi-column `GROUP BY`, relative change |
| `05_volatility.sql` | How volatile is each currency, year by year? | Chained CTEs, `STDDEV`, annualisation (×√252) |
| `06_chf_crisis_days.sql` | Did the Swiss franc act as a safe haven on crisis days? | `WHERE ... IN (...)` filter on key dates |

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

Example output of `05_volatility.sql` (annualised volatility, in %):

```
┌──────────┬─────────┬───────────────┬────────────────┐
│ currency │  year   │ daily_vol_pct │ annual_vol_pct │
├──────────┼─────────┼───────────────┼────────────────┤
│ CHF      │ 2024    │         0.339 │           5.39 │
│ CHF      │ 2025    │         0.294 │           4.67 │
│ CHF      │ 2026    │         0.263 │           4.17 │
│ GBP      │ 2024    │         0.257 │           4.08 │
│ GBP      │ 2025    │         0.297 │           4.72 │
│ GBP      │ 2026    │         0.191 │           3.03 │
│ JPY      │ 2024    │         0.591 │           9.38 │
│ JPY      │ 2025    │         0.507 │           8.05 │
│ JPY      │ 2026    │         0.424 │           6.74 │
│ USD      │ 2024    │         0.374 │           5.94 │
│ USD      │ 2025    │         0.496 │           7.88 │
│ USD      │ 2026    │         0.355 │           5.63 │
└──────────┴─────────┴───────────────┴────────────────┘
```

## Key findings

Rates are expressed as units of foreign currency per 1 euro: a falling rate means the foreign currency got stronger.

- **August 2024 yen carry-trade unwind.** The two largest daily moves in the dataset are on the yen: -2.89% on 31 July 2024, the day the Bank of Japan raised rates, then -3.34% on 5 August 2024, when investors rushed to close positions financed in cheap yen.
  *Source: [BIS Bulletin No 90 – The market turbulence and carry trade unwind of August 2024](https://www.bis.org/publ/bisbull90.pdf)*
- **April 2025 tariff shock.** Two of the five largest daily moves are on the US dollar:
  +2.72% on 3 April 2025 and +2.38% on 11 April 2025. They follow the "Liberation Day"
  tariffs announced by the US on 2 April 2025 and the trade escalation with China,
  which raised its own tariffs on US goods to 125% on 11 April. Both events made the
  dollar weaken against the euro.
  *Sources: [Reuters, 3 April 2025](https://fidelity.com/news/article/default/202504030712RTRSNEWSCOMBINED_L2N3QH0F1_1) · [Reuters, 11 April 2025](https://www.kitco.com/news/off-the-wire/2025-04-11/us-dollar-under-pressure-investors-are-shaken-trade-war)*
- **March 2025: the euro moves, not the yen.** On 5 March 2025, the EUR/JPY rate rose
  by 2.29%. This time the move came from the euro side: Germany announced a large
  defence and infrastructure spending plan, easing its "debt brake", and the euro
  strengthened.
  *Source: [Morningstar – German fiscal bazooka sends euro, Bund yields surging](https://www.morningstar.com/markets/german-fiscal-bazooka-sends-euro-bund-yields-surging)*
- **The Swiss franc as a safe haven.** On the crisis days identified above, the EUR/CHF
  rate fell by 1.37% on 5 August 2024, 0.05% on 3 April 2025 and 1.37% on 4 April 2025:
  the franc strengthened or stayed stable against the euro, never the opposite. A -1.37% move is
  about 4 times the franc's usual daily volatility in 2024 (0.34%), which shows how
  exceptional these days were.
  *Source: [Reuters, 4 April 2025](https://fidelity.com/news/article/default/202504040655RTRSNEWSCOMBINED_L2N3QI083_1)*

## Roadmap

- [x] Extract daily exchange rates from the ECB API
- [x] Load into DuckDB and write first SQL analyses
- [x] Data quality checks (duplicates, nulls, gaps, outliers, freshness)
- [x] Fourth currency (CHF) and volatility analysis
- [ ] Add interest rates (ECB key rates)
- [ ] Streamlit dashboard
- [ ] V2: Docker, dbt models, Prefect orchestration, automated tests

## Data source

Exchange rates: [ECB Data Portal](https://data.ecb.europa.eu/) – European Central Bank, `EXR` dataset (euro foreign exchange reference rates).

## Author

**Yoann Lehong Cheffson** – Engineering student at EFREI Paris, looking for a data engineering apprenticeship (September 2027).
[GitHub](https://github.com/Yoannlcf)

# ECB Exchange Rates Pipeline

[![Tests](https://github.com/Yoannlcf/ecb-rates-pipeline/actions/workflows/tests.yml/badge.svg)](https://github.com/Yoannlcf/ecb-rates-pipeline/actions/workflows/tests.yml)
[![Daily pipeline](https://github.com/Yoannlcf/ecb-rates-pipeline/actions/workflows/daily.yml/badge.svg)](https://github.com/Yoannlcf/ecb-rates-pipeline/actions/workflows/daily.yml)

A data pipeline that collects daily euro exchange rates and the three ECB key interest rates from the **European Central Bank (ECB) API**, loads them into a **DuckDB** database, checks their quality, transforms them with **dbt** and analyses them with **SQL**. It runs **every weekday on GitHub Actions**.

> Personal project built to learn data engineering on real financial data.
> Status: **V2 complete**: automated tests, CI, Docker, dbt, Prefect orchestration and a daily run on GitHub Actions (see [Roadmap](#roadmap)).

**🔗 Live dashboard: [ecb-rates-yoann.streamlit.app](https://ecb-rates-yoann.streamlit.app/)**

**📄 Technical documentation** (in French, 20 pages): [docs/documentation_fr.pdf](docs/documentation_fr.pdf)

![Dashboard screenshot](docs/dashboard.png)

## Tech stack

Python · pandas · requests · DuckDB · SQL · dbt · Prefect · Streamlit · Git · pytest · GitHub Actions · Docker

## Architecture

```mermaid
flowchart LR
    A[ECB Data Portal API] -->|fetch_ecb.py| B[(Raw CSV<br/>exchange rates)]
    A -->|fetch_ecb_interest_rates.py| F[(Raw CSV<br/>key interest rates)]
    B -->|load_to_duckdb.py| C[(DuckDB<br/>raw_exchange_rates<br/>raw_interest_rates)]
    F -->|load_to_duckdb.py| C
    C -->|run_query.py + sql/*.sql| D[Analysis results]
    C -->|run_checks.py + sql/checks/*.sql| E{Data quality checks}
    E -->|all passed: dbt build| H[(dbt marts<br/>fct_daily_rates<br/>agg_yearly_volatility)]
    H -->|GitHub Actions, every weekday| R[(GitHub release<br/>ecb.duckdb)]
    R -->|streamlit_app.py| G[Online dashboard]
```

| Step | Script | What it does |
|------|--------|--------------|
| Extract | `src/fetch_ecb.py` | Calls the ECB API (`EXR` dataset) for daily EUR→USD, GBP, JPY and CHF reference rates since 2024 and keeps only the useful columns. |
| Extract | `src/fetch_ecb_interest_rates.py` | Calls the ECB API (`FM` dataset) for the full history of the three key rates: deposit facility, main refinancing operations and marginal lending facility. |
| Load | `src/load_to_duckdb.py` | Loads both raw CSV files into local DuckDB tables. Safe to re-run (`CREATE OR REPLACE`). |
| Check | `src/run_checks.py` | Runs the data quality checks in `sql/checks/` (duplicates, nulls, gaps, outliers, freshness, order of the key rates). If one fails, the pipeline stops before dbt. |
| Transform | `src/run_dbt.py` + `ecb_dbt/` | Runs `dbt build`: staging views, then the mart tables read by the dashboard, with 18 data tests. |
| Analyse | `src/run_query.py` | Runs any SQL file from `sql/` and prints the result. |
| Orchestrate | `src/flow.py` | Runs all the steps as a Prefect flow: parallel downloads, retries on API errors, logs of each step. |
| Orchestrate | `src/pipeline.py` | The same steps without Prefect, in one command. |
| Schedule | `.github/workflows/daily.yml` | Runs the flow every weekday on GitHub Actions and publishes the database in a GitHub release. |
| Visualise | `streamlit_app.py` + `src/refresh.py` | Interactive dashboard. Downloads the published database, or runs the pipeline itself if it is missing or too old, and shows the data quality status. |

## Project structure

```
ecb-rates-pipeline/
├── src/                 # Python scripts (extract, load, checks, dbt, pipeline, Prefect flow, refresh)
├── ecb_dbt/             # dbt project: staging and mart models, data tests
├── sql/                 # Analytical SQL queries
│   └── checks/          # Data quality checks
├── docs/                # Documentation (PDF) and README images
├── tests/               # pytest tests (extraction, quality checks, dbt models, refresh of the dashboard)
├── .github/workflows/   # tests.yml: CI on every push; daily.yml: daily run of the pipeline
├── data/                # Generated locally, not versioned
├── streamlit_app.py     # Dashboard
├── requirements.txt
├── requirements-dev.txt # + pytest and Prefect
├── pyproject.toml       # pytest settings
├── Dockerfile           # Image recipe: Python 3.14 + libraries + code
├── compose.yaml         # One-command start, with a volume for the data
└── README.md
```

## Getting started

### Option 1: with Docker (recommended)

Requirements: Docker Desktop. Nothing else to install.

```bash
git clone https://github.com/Yoannlcf/ecb-rates-pipeline.git
cd ecb-rates-pipeline
docker compose up --build
```

Then open http://localhost:8501. On first start, the dashboard downloads the database published by the daily run. The data is kept in a Docker volume, so it survives restarts.

### Option 2: with a local Python environment

Requirements: Python 3.12+ and Git. No API key is needed.

```bash
git clone https://github.com/Yoannlcf/ecb-rates-pipeline.git
cd ecb-rates-pipeline

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

python -m src.pipeline                   # 1. download both sources, load them into DuckDB, check them, run dbt
python src/run_checks.py                 # 2. see the result of each quality check
python src/run_query.py sql/01_overview.sql   # 3. run a query
streamlit run streamlit_app.py           # 4. open the dashboard
```

## Data quality checks

Each check is a SQL query that returns the **problematic rows**: 0 rows means the check passes. This is the same convention as dbt tests. The first six look at the exchange rates and are written for any currency, so adding a new one (CHF) required no change to them. The last two look at the ECB key rates.

| File | What it checks |
|------|----------------|
| `01_no_duplicates.sql` | Only one rate per currency and per day |
| `02_no_nulls.sql` | No missing date, currency or rate |
| `03_positive_rates.sql` | Every rate is strictly positive |
| `04_no_missing_days.sql` | No gap longer than 5 days between two observations (weekends and ECB holidays such as Easter are allowed) |
| `05_no_extreme_moves.sql` | No daily move above 5% (the largest real move in the dataset is 3.34%) |
| `06_data_is_fresh.sql` | The latest observation is at most 5 days old |
| `07_key_rates_no_nulls.sql` | No missing key rate (the main refinancing rate is allowed to be empty from June 2000 to October 2008: the ECB used auctions, without a fixed rate) |
| `08_key_rates_in_order.sql` | Deposit rate ≤ main refinancing rate ≤ marginal lending rate, on every date since 1999 |

```
PASS  01_no_duplicates.sql
PASS  02_no_nulls.sql
PASS  03_positive_rates.sql
PASS  04_no_missing_days.sql
PASS  05_no_extreme_moves.sql
PASS  06_data_is_fresh.sql
PASS  07_key_rates_no_nulls.sql
PASS  08_key_rates_in_order.sql

8/8 checks passed
```

## dbt models

The `ecb_dbt/` project turns the raw tables into clean, tested tables. dbt builds the models in dependency order, using `ref()`.

| Layer | Model | Materialisation | Content |
|-------|-------|-----------------|---------|
| Staging | `stg_exchange_rates` | view | Typed and cleaned exchange rates, with a `rate_id` key (currency + date) |
| Staging | `stg_interest_rates` | view | Typed and cleaned ECB key rates |
| Mart | `fct_daily_rates` | table | One row per day and currency: rate, daily % change (`LAG`) and the three ECB key rates in effect (`ASOF JOIN`) |
| Mart | `agg_yearly_volatility` | table | Annualised volatility per currency and year |
| Mart | `last_build` | table | Time of the last build in which every data test passed, shown on the dashboard |

The dashboard reads only the mart tables. The 18 data tests (`unique`, `not_null`, `accepted_values` and a custom test on extreme moves) run with every build:

```bash
cd ecb_dbt
dbt build --profiles-dir .
dbt docs generate --profiles-dir . && dbt docs serve --profiles-dir .   # documentation and lineage graph
```

## Daily run on GitHub Actions

`.github/workflows/daily.yml` runs the pipeline **every weekday at 17:23, Paris time**, after the ECB publishes its reference rates (around 16:00). It does not depend on my computer:

1. GitHub starts a new Linux machine and installs the libraries;
2. the machine runs the Prefect flow described below: extraction, loading, quality checks, dbt;
3. if everything passed, it publishes the DuckDB file in the [`daily-data` release](https://github.com/Yoannlcf/ecb-rates-pipeline/releases/tag/daily-data), in place of the previous one.

If a step fails, nothing is published: the dashboard keeps the last good version and GitHub notifies me. The same workflow also runs when the code of the pipeline changes, and it can be started by hand.

The online dashboard looks for a more recent database once per hour (`src/refresh.py`). It runs the pipeline itself only as a safety net, when the most recent database is more than 4 days old: from Friday evening to Monday evening, 3 days without a new one are normal.

Two limits of GitHub's free scheduler: a run can start late when GitHub is busy, and the schedule of a public repository is paused after [60 days without activity](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).

## Orchestration with Prefect

`src/flow.py` runs the pipeline as a **Prefect flow**. Each step is a task, tracked separately in the Prefect UI:

- the two extractions run **in parallel** and are **retried** 3 times, 60 seconds apart, if the ECB API fails;
- the 8 quality checks run **before dbt**: bad raw data stops the flow, so no model is built on top of it;
- GitHub Actions starts the flow every weekday. `python -m src.flow --serve` also runs it on a schedule from a computer, which is useful to follow the runs in the Prefect UI.

```bash
pip install -r requirements-dev.txt
python -m src.flow                 # run the flow once

# With the Prefect UI (two terminals)
prefect config set PREFECT_API_URL=http://127.0.0.1:4200/api
prefect server start               # terminal 1, then open http://127.0.0.1:4200
python -m src.flow --serve         # terminal 2: runs the flow on its schedule
```

![Prefect flow run](docs/prefect_run.png)

## Automated tests

The project is tested with **pytest**, and **GitHub Actions** runs the tests on every push. The CI also checks that the dbt project compiles (`dbt parse`).

- `tests/test_checks.py` tests the quality checks themselves: each check runs on a small in-memory DuckDB table. It must pass on clean data and fail on a deliberately broken row (duplicate, null, negative rate, gap, extreme move, old data, key rates in the wrong order).
- `tests/test_fetch.py` tests the extract functions with a fake ECB API response (mocking), so the tests are fast, work offline and always give the same result.
- `tests/test_pipeline.py` tests the quality gate: bad raw data must stop the pipeline before dbt.
- `tests/test_dbt.py` runs a real `dbt build` on a few rows and checks the result: key rates in effect on each day, first trading day of a year, failed data test.
- `tests/test_refresh.py` tests how the dashboard chooses its database: published one, local one or new run of the pipeline.

```bash
pip install -r requirements-dev.txt
pytest -v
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
| `07_asof_join.sql` | Which ECB rate was in effect on a given day? | `ASOF JOIN` between two tables |
| `08_monthly_fx_vs_rates.sql` | How did EUR/USD evolve compared with the ECB deposit rate? | `ASOF JOIN` in a CTE, monthly `MIN` / `MAX` to spot rate decisions |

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
- **ECB rates and EUR/USD do not move the way basic theory suggests.** The ECB cut its
  deposit rate eight times between June 2024 and June 2025 (from 4.00% to 2.00%), yet the
  monthly average EUR/USD rose from 1.04 in January 2025 to 1.17 in July 2025. It then
  raised the rate three times in 2026 (to 2.25% in June, 2.50% in September and 2.75% on 23 December), while EUR/USD
  fell from 1.18 in February to 1.08 in December. A single policy rate is not enough to
  explain an exchange rate: what matters is the gap with US rates, along with other
  factors such as the 2025 tariff shock. Adding US Federal Reserve rates is a next step
  to test this.
  *Data: ECB Data Portal, `FM` dataset (deposit facility rate), query `08_monthly_fx_vs_rates.sql`*

## Roadmap

- [x] Extract daily exchange rates from the ECB API
- [x] Load into DuckDB and write first SQL analyses
- [x] Data quality checks (duplicates, nulls, gaps, outliers, freshness)
- [x] Fourth currency (CHF) and volatility analysis
- [x] Add interest rates (ECB deposit facility rate) and join them with exchange rates
- [x] Streamlit dashboard, deployed online with automatic data refresh
- [x] V2: automated tests (pytest) and CI (GitHub Actions)
- [x] V2: Docker image and Docker Compose
- [x] V2: dbt models (staging and marts) with data tests, used by the dashboard
- [x] V2: Prefect orchestration (parallel tasks, retries, quality gate)
- [x] Technical documentation in French (LaTeX, 20 pages)
- [x] Scheduled run every weekday on GitHub Actions, so that the pipeline no longer depends on my computer
- [x] The three ECB key interest rates instead of the deposit rate only, with their own quality checks
- [ ] US Federal Reserve rates, to compare EUR/USD with the gap between the two central banks

## Data source

- Exchange rates: [ECB Data Portal](https://data.ecb.europa.eu/) – European Central Bank, `EXR` dataset (euro foreign exchange reference rates).
- Interest rates: [ECB Data Portal](https://data.ecb.europa.eu/) – European Central Bank, `FM` dataset (key interest rates).

## Author

**Yoann Lehong Cheffson** – Engineering student at EFREI Paris, looking for a 24-month data engineering apprenticeship from September 2027.
[Portfolio](https://yoannlcf.github.io) · [GitHub](https://github.com/Yoannlcf)

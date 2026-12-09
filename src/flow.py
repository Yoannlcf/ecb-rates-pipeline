"""
The pipeline as a Prefect flow: same steps as src/pipeline.py, plus what an
orchestrator adds:
    - each step is a *task*, tracked separately (state, duration, logs);
    - the API calls are retried automatically if the ECB servers fail;
    - the flow can run on a schedule (every weekday after the ECB publishes its rates);
    - every run is visible in the Prefect web interface.

Usage (from the project root, with the virtual environment activated):
    python -m src.flow            # run the flow once
    python -m src.flow --serve    # keep running and start the flow on its schedule
"""

import sys

from prefect import flow, get_run_logger, task
from prefect.schedules import Cron

from src import fetch_ecb, fetch_ecb_interest_rates, load_to_duckdb, run_dbt
from src.run_checks import run_all_checks


# retries=3: if the ECB API answers with an error or a timeout, Prefect waits
# 60 seconds and tries again, up to 3 times, before marking the task as failed.
@task(retries=3, retry_delay_seconds=60)
def extract_exchange_rates() -> None:
    fetch_ecb.main()


@task(retries=3, retry_delay_seconds=60)
def extract_interest_rates() -> None:
    fetch_ecb_interest_rates.main()


@task
def load() -> None:
    load_to_duckdb.main()


@task
def check_raw_data() -> None:
    """Run the 6 SQL quality checks. Fail the task (and stop the flow) if one fails."""
    logger = get_run_logger()
    results = run_all_checks()
    failed = [name for name, problems in results if not problems.empty]
    logger.info(f"{len(results) - len(failed)}/{len(results)} quality checks passed")
    if failed:
        raise ValueError(f"Data quality checks failed: {', '.join(failed)}")


@task
def transform() -> None:
    run_dbt.main()


@flow(name="ecb-rates-pipeline", log_prints=True)  # log_prints: print() goes to the Prefect logs
def ecb_pipeline() -> None:
    # The two extractions do not depend on each other: .submit() runs them in parallel.
    fx = extract_exchange_rates.submit()
    rates = extract_interest_rates.submit()
    fx.result()     # wait for both before loading
    rates.result()

    load()
    check_raw_data()  # bad raw data stops the flow here: dbt never builds on top of it
    transform()


if __name__ == "__main__":
    if "--serve" in sys.argv:
        # Every weekday (1-5) at 17:00, Paris time: the ECB publishes its reference rates around 16:00.
        ecb_pipeline.serve(name="daily", schedule=Cron("0 17 * * 1-5", timezone="Europe/Paris"))
    else:
        ecb_pipeline()

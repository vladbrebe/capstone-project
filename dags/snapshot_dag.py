"""Run snapshots.py once a day."""

import sys
from datetime import datetime, timedelta
from pathlib import Path

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag

REPO = Path(__file__).resolve().parents[1]


@dag(
    dag_id="student06_film_snapshots",
    schedule="0 9 * * *",  # 09:00 UTC every day
    start_date=datetime(2026, 12, 24),
    catchup=False,
    max_active_runs=1,
)
def film_snapshots():
    BashOperator(
        task_id="take_snapshot",
        bash_command=f"{sys.executable} snapshots.py",
        cwd=str(REPO),
        retries=2,
        retry_delay=timedelta(minutes=10),
    )


film_snapshots()

"""Job Market Radar: load job ads from Arbeitnow into the raw layer of the warehouse."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from airflow.providers.common.sql.operators.sql import SQLExecuteQueryOperator
from airflow.providers.postgres.hooks.postgres import PostgresHook
from airflow.sdk import dag, task

from job_radar import arbeitnow

RAW_DIR = Path("/opt/airflow/data/raw/arbeitnow")

UPSERT_SQL = """
    INSERT INTO raw.jobs (source, job_id, payload, last_seen_at)
    VALUES (%s, %s, %s, NOW())
    ON CONFLICT (source, job_id) DO UPDATE
    SET payload = EXCLUDED.payload,
        last_seen_at = NOW()
"""


@dag(
    schedule="0 6 * * *",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    default_args={"retries": 3, "retry_delay": timedelta(minutes=2)},
    template_searchpath=["/opt/airflow/sql"],
    tags=["job-radar"],
)
def job_radar():
    create_tables = SQLExecuteQueryOperator(
        task_id="create_tables",
        conn_id="warehouse",
        sql="create_raw_tables.sql",
    )

    @task
    def extract_jobs() -> str:
        jobs = arbeitnow.fetch_raw_jobs(max_pages=3)
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        path = RAW_DIR / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%S}.json"
        path.write_text(json.dumps(jobs))
        print(f"Saved {len(jobs)} jobs to {path}")
        return str(path)

    @task
    def load_raw(path: str) -> int:
        jobs = json.loads(Path(path).read_text())
        rows = [("arbeitnow", job["slug"], json.dumps(job)) for job in jobs]
        hook = PostgresHook(postgres_conn_id="warehouse")
        with hook.get_conn() as conn, conn.cursor() as cur:
            cur.executemany(UPSERT_SQL, rows)
        print(f"Upserted {len(rows)} jobs into raw.jobs")
        return len(rows)

    @task
    def check_counts(loaded: int):
        hook = PostgresHook(postgres_conn_id="warehouse")
        total = hook.get_first("SELECT COUNT(*) FROM raw.jobs")[0]
        new_today = hook.get_first(
            "SELECT COUNT(*) FROM raw.jobs WHERE first_seen_at::date = CURRENT_DATE"
        )[0]
        print(f"Loaded this run: {loaded} | total in raw.jobs: {total} | first seen today: {new_today}")
        if loaded == 0:
            raise ValueError("No jobs loaded - is the API down?")
        if total < loaded:
            raise ValueError("Fewer rows in the table than we just loaded - something is wrong")

    path = extract_jobs()
    loaded = load_raw(path)
    create_tables >> loaded
    check_counts(loaded)


job_radar()
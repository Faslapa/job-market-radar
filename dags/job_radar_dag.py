"""Job Market Radar: load job ads from Arbeitnow and the Bundesagentur fuer Arbeit into raw.jobs."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from airflow.providers.common.sql.operators.sql import SQLExecuteQueryOperator
from airflow.providers.postgres.hooks.postgres import PostgresHook
from airflow.sdk import dag, task

from job_radar import arbeitnow, ba
from airflow.providers.standard.operators.bash import BashOperator

RAW_DIR = Path("/opt/airflow/data/raw")
SOURCES = ["arbeitnow", "ba"]
ID_FIELDS = {"arbeitnow": "slug", "ba": "referenznummer"}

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
    def extract(source: str) -> dict:
        if source == "arbeitnow":
            jobs = arbeitnow.fetch_raw_jobs(max_pages=3)
        elif source == "ba":
            jobs = ba.fetch_raw_jobs()
            failed = ba.add_descriptions(jobs)
            print(f"[ba] descriptions: {len(jobs) - failed} ok, {failed} failed")
        else:
            raise ValueError(f"Unknown source: {source}")

        folder = RAW_DIR / source
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%S}.json"
        path.write_text(json.dumps(jobs))
        print(f"[{source}] saved {len(jobs)} jobs to {path}")
        return {"source": source, "path": str(path)}

    @task
    def load_raw(batch: dict) -> int:
        source = batch["source"]
        jobs = json.loads(Path(batch["path"]).read_text())
        rows = [(source, job[ID_FIELDS[source]], json.dumps(job)) for job in jobs]
        hook = PostgresHook(postgres_conn_id="warehouse")
        with hook.get_conn() as conn, conn.cursor() as cur:
            cur.executemany(UPSERT_SQL, rows)
        print(f"[{source}] upserted {len(rows)} jobs into raw.jobs")
        return len(rows)

    @task
    def check_counts(loaded: list[int]):
        loaded = list(loaded)
        hook = PostgresHook(postgres_conn_id="warehouse")
        for source, total in hook.get_records("SELECT source, COUNT(*) FROM raw.jobs GROUP BY source"):
            print(f"raw.jobs from {source}: {total}")
        print(f"Loaded this run per source: {loaded}")
        if any(count == 0 for count in loaded):
            raise ValueError("A source loaded 0 jobs - is its API down?")

        dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command="cd /opt/airflow/dbt && /home/airflow/dbt_venv/bin/dbt build",
        retries=0,
    )

        dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command="cd /opt/airflow/dbt && /home/airflow/dbt_venv/bin/dbt build",
        retries=0,
    )

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command="cd /opt/airflow/dbt && /home/airflow/dbt_venv/bin/dbt build",
        retries=0,
    )

    batches = extract.expand(source=SOURCES)
    loaded = load_raw.expand(batch=batches)
    create_tables >> loaded
    check_counts(loaded) >> dbt_build

job_radar()
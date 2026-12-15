from datetime import datetime

from airflow.sdk import dag, task


@dag(
    schedule="@daily",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    tags=["day2"],
)
def hello_job_radar():

    @task
    def find_jobs():
        jobs = ["Data Engineer", "AI Engineer", "Analytics Engineer"]
        print(f"Found {len(jobs)} jobs")
        return jobs

    @task
    def count_jobs(jobs: list):
        for job in jobs:
            print(f"- {job}")
        print(f"Total: {len(jobs)}")

    count_jobs(find_jobs())


hello_job_radar()
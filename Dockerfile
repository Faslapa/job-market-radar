FROM apache/airflow:3.1.0

# dbt gets its own virtual environment inside the image,
# so its packages can't clash with Airflow's packages
RUN python -m venv /home/airflow/dbt_venv \
    && /home/airflow/dbt_venv/bin/pip install --no-cache-dir \
       "dbt-core>=1.10,<1.13.0a0" dbt-postgres

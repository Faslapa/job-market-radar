# job-market-radar

A daily pipeline that collects data and AI job ads in Germany and shows which skills they ask for, including how much German.

I built it while looking for data engineering jobs myself. I wanted real numbers instead of guessing what to learn next, and a project where I use the tools German job ads keep asking for: Airflow, Docker, dbt and CI.

## What it found

From 497 data and AI job ads (collected 23 December 2026, every ad with its full description):

| Skill | Share of ads |
|---|---|
| Python | 62.6% |
| English | 60.8% |
| German | 43.1% |
| SQL | 42.9% |
| LLMs | 40.8% |
| Machine Learning | 39.8% |
| CI/CD | 26.2% |
| ETL / ELT | 24.9% |
| Azure | 24.7% |
| AWS | 18.5% |
| RAG | 15.9% |
| Docker | 14.3% |

- LLM skills are already in 4 out of 10 data and AI ads.
- Azure is ahead of AWS.
- 172 of the 497 ads (about a third) ask for German at B2 or higher. Of the ads that name a level at all, 80% ask for B2 or more.

This is one snapshot from two job boards, and skills are found by keywords, so it can't tell "required" from "nice to have". Still, it was enough to change what I'm learning next.

## How it works

```
Arbeitnow API ──┐
                ├─> extract (one task per source) ─> raw JSON files ─> raw.jobs (Postgres)
BA Jobsuche API ┘                                                          │
                                                                           v
                                         dbt: stg_arbeitnow, stg_ba ─> analytics.jobs ─> tests
                                                                           │
                                                                           v
                                                     skill report (140 skills, German level)
```

Everything runs in Docker Compose: Airflow 3 (scheduler, api-server, dag-processor), one Postgres for Airflow's metadata and one as the warehouse.

The DAG `job_radar` runs every day at 06:00 UTC:

1. `create_tables` creates the raw table if it doesn't exist.
2. `extract` runs once per source in parallel (dynamic task mapping). Arbeitnow returns all kinds of jobs; the Bundesagentur für Arbeit (BA) is searched for 5 data and AI job titles, and each BA job's full description is fetched from a separate endpoint.
3. `load_raw` upserts the jobs into `raw.jobs` as JSON. Re-running never creates duplicates.
4. `check_counts` fails the run if a source returns 0 jobs.
5. `dbt_build` cleans both sources into the same columns, removes jobs posted on both sites, and runs the dbt tests.

Some decisions:

- Raw data is stored exactly as the APIs send it. If my cleaning logic is wrong, I can rebuild everything without calling the APIs again.
- Cleaning happens in dbt (SQL), not in Python: titles without "(m/w/d)", yearly salaries in euros, empty values as NULL.
- The same job on both sites is matched by clean title, company and city. The BA copy is kept because it has the salary.
- dbt runs in its own virtual environment inside the Airflow image, so its packages can't clash with Airflow's.
- API errors are retried 3 times; a failed dbt test is not, because bad data stays bad.

## Run it

You need Docker Desktop and about 4 GB of memory for Docker.

```bash
git clone https://github.com/Faslapa/job-market-radar.git
cd job-market-radar
cp .env.example .env
```

In `.env`, set `AIRFLOW_UID` to the output of `id -u` and `AIRFLOW__API_AUTH__JWT_SECRET` to a random string (`openssl rand -hex 32`). Then:

```bash
docker compose up -d --build
```

Open http://localhost:8080 (no login, local setup only), unpause `job_radar` and trigger it. The first run takes about 5 minutes because of the BA descriptions.

Query the result:

```bash
docker compose exec warehouse-db psql -U warehouse -d jobs -c "SELECT source, COUNT(*) FROM analytics.jobs GROUP BY source;"
```

## Tests

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest -v
```

46 unit tests check the API clients (with a fake API, no internet needed) and the skill extraction. GitHub Actions runs them on every push. dbt has 11 more tests on the data itself (unique IDs, no empty titles, minimum salary never above maximum).

The skill report:

```bash
docker compose up -d warehouse-db
PYTHONPATH=src python scripts/skill_report.py
```

## Things I ran into

- My first Airflow task failed with "Signature verification failed". In Airflow 3 the containers sign tokens with a shared secret, and mine weren't sharing one.
- A database called "jobsAIRFLOW_UID=501" did not exist: `echo >>` had glued two lines of `.env` together because the file had no final line break. The same thing later broke `.gitignore`, which is how my `.venv` (with a 133 MB file) ended up in a commit that GitHub rejected.
- Arbeitnow returned 70 duplicate jobs across pages, because new ads push older ones onto the next page while you read.
- The BA API that most tutorials use (v4) returned 403. Search works on v6, but job details only answer on v4.
- Some BA salaries were typed in thousands (70 to 100 instead of 70,000 to 100,000), and some were monthly. I keep yearly salaries only and treat anything outside 20,000 to 300,000 € as a typo.
- My first skill numbers said only 13.6% of data jobs ask for Python. 73% of the jobs had no description, so they could never match. Fetching the BA descriptions fixed it.
- pip installed a beta version of dbt, which then failed on an SSL certificate error on my Mac. Pinning `dbt-core<1.13.0a0` fixed both.

## Next

- Use an LLM to extract skills and compare it with the keyword approach on hand-labelled ads
- Match my CV against new jobs every day
- Set `max_active_runs=1` so two runs can't download the same data at the same time

## Data

- [Arbeitnow](https://www.arbeitnow.com) job board API
- Bundesagentur für Arbeit job search, through the unofficial API documented by [bundesAPI](https://github.com/bundesAPI/jobsuche-api)

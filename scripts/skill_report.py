"""Quick report: which skills do the data and AI jobs in the warehouse ask for?

Run from the project folder (warehouse running):  PYTHONPATH=src python scripts/skill_report.py
"""

import os
import re
from collections import Counter

from job_radar.skills import extract_skills, german_level

DATA_AI_TITLE = re.compile(
    r"data|daten|machine learning|\bml\b|\bai\b|\bki\b|analytics|business intelligence|\bbi\b|llm|mlops",
    re.IGNORECASE,
)


def summarize(rows):
    """rows = [(job_key, source, title_clean, description)] -> (number of jobs, skills, german levels, with text)"""
    jobs = [r for r in rows if DATA_AI_TITLE.search(r[2] or "")]
    skills, levels = Counter(), Counter()
    with_description = 0
    for _key, _source, title, description in jobs:
        if not description:
            continue  # title only (BA search): too little text to count skills fairly
        with_description += 1
        text = f"{title}\n{description}"
        skills.update(extract_skills(text))
        levels[german_level(text) or "not mentioned"] += 1
    return len(jobs), skills, levels, with_description


def main():
    import psycopg2

    conn = psycopg2.connect(
        host=os.getenv("DBT_HOST", "localhost"),
        port=int(os.getenv("DBT_PORT", "5433")),
        user=os.getenv("WAREHOUSE_USER", "warehouse"),
        password=os.getenv("WAREHOUSE_PASSWORD", "warehouse"),
        dbname=os.getenv("WAREHOUSE_DB", "jobs"),
    )
    with conn, conn.cursor() as cur:
        cur.execute("SELECT job_key, source, title_clean, description FROM analytics.jobs")
        rows = cur.fetchall()

    total, skills, levels, with_description = summarize(rows)
    print(f"Data & AI jobs: {total} (with a full description: {with_description})")
    print(f"Percentages below are out of the {with_description} jobs with a description.\n")
    print("Top 25 skills:")
    for skill, count in skills.most_common(25):
        print(f"  {skill:<30} {count:>4}  {100 * count / with_description:5.1f}%")
    print("\nGerman level asked for:")
    for level, count in sorted(levels.items()):
        print(f"  {level:<15} {count:>4}  {100 * count / with_description:5.1f}%")


if __name__ == "__main__":
    main()

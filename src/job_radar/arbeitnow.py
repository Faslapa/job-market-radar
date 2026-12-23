"""Client for the free Arbeitnow job board API."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

import requests

API_URL = "https://www.arbeitnow.com/api/job-board-api"


@dataclass
class Job:
    source: str
    job_id: str
    title: str
    company: str
    location: str
    remote: bool
    url: str
    tags: list[str]
    job_types: list[str]
    description: str
    posted_at: datetime


def parse_job(raw: dict) -> Job:
    """Turn one job from the API into a clean Job object."""
    return Job(
        source="arbeitnow",
        job_id=raw["slug"],
        title=raw["title"].strip(),
        company=raw["company_name"].strip(),
        location=(raw.get("location") or "").strip(),
        remote=bool(raw.get("remote")),
        url=raw["url"],
        tags=raw.get("tags") or [],
        job_types=raw.get("job_types") or [],
        description=raw.get("description") or "",
        posted_at=datetime.fromtimestamp(raw["created_at"], tz=timezone.utc),
    )


def fetch_page(page: int, session=None, timeout: int = 30) -> list[dict]:
    """Download one page of jobs. Raises an error if the API fails."""
    response = (session or requests).get(API_URL, params={"page": page}, timeout=timeout)
    response.raise_for_status()
    return response.json().get("data", [])


def fetch_jobs(max_pages: int = 3, session=None) -> list[Job]:
    """Download up to max_pages pages and return each job once."""
    jobs = {}
    for page in range(1, max_pages + 1):
        raw_jobs = fetch_page(page, session=session)
        if not raw_jobs:
            break
        for raw in raw_jobs:
            job = parse_job(raw)
            jobs[job.job_id] = job  # same id again -> replaced, not added twice
    return list(jobs.values())
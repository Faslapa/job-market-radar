"""Client for the Bundesagentur für Arbeit job search (unofficial API, documented by bundesAPI)."""

from __future__ import annotations

import base64
import time
from urllib.parse import quote

import requests

SEARCH_URL = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v6/jobs"
# the search works on v6, but the details endpoint only answers on v4
DETAILS_URL = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v4/jobdetails/{code}"
HEADERS = {"X-API-Key": "jobboerse-jobsuche"}

SEARCH_TERMS = [
    "Data Engineer",
    "Analytics Engineer",
    "AI Engineer",
    "Machine Learning Engineer",
    "Data Scientist",
]


def search_page(term: str, page: int, size: int = 50, session=None, timeout: int = 30) -> list[dict]:
    """Download one page of search results for one search term."""
    params = {"was": term, "angebotsart": 1, "page": page, "size": size}
    response = (session or requests).get(SEARCH_URL, headers=HEADERS, params=params, timeout=timeout)
    response.raise_for_status()
    return response.json().get("ergebnisliste", [])


def fetch_raw_jobs(terms=SEARCH_TERMS, max_pages: int = 2, size: int = 50, session=None) -> list[dict]:
    """Search every term and return each job once, with the search terms that found it."""
    jobs = {}
    for term in terms:
        for page in range(1, max_pages + 1):
            raw_jobs = search_page(term, page, size=size, session=session)
            for raw in raw_jobs:
                job = jobs.setdefault(raw["referenznummer"], raw)
                job.setdefault("search_terms", [])
                if term not in job["search_terms"]:
                    job["search_terms"].append(term)
            if len(raw_jobs) < size:  # last page reached
                break
    return list(jobs.values())


def fetch_description(refnr: str, session=None, timeout: int = 30) -> str | None:
    """Download the full job description for one job. The API wants the ID Base64-encoded."""
    code = quote(base64.b64encode(refnr.encode()).decode(), safe="")
    response = (session or requests).get(DETAILS_URL.format(code=code), headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    return response.json().get("stellenangebotsBeschreibung")


def add_descriptions(jobs: list[dict], session=None, pause: float = 0.2) -> int:
    """Add a "description" to each job. One failed job is skipped; if most fail, raise."""
    failed = 0
    for job in jobs:
        try:
            job["description"] = fetch_description(job["referenznummer"], session=session)
        except requests.RequestException:
            failed += 1
        time.sleep(pause)  # be polite: at most ~5 requests per second
    if jobs and failed > len(jobs) / 2:
        raise RuntimeError(f"Details failed for {failed} of {len(jobs)} jobs - is the endpoint blocked?")
    return failed

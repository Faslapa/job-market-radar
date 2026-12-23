"""Client for the Bundesagentur für Arbeit job search (unofficial API, documented by bundesAPI)."""

from __future__ import annotations

import requests

SEARCH_URL = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v6/jobs"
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
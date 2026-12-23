from datetime import datetime, timezone

import pytest
import requests

from job_radar import arbeitnow


def make_raw_job(slug="data-engineer-berlin-1", **changes):
    raw = {
        "slug": slug,
        "company_name": "  Example GmbH ",
        "title": " Data Engineer (m/w/d) ",
        "description": "<p>Python, SQL and Airflow</p>",
        "remote": True,
        "url": f"https://www.arbeitnow.com/jobs/{slug}",
        "tags": ["Data"],
        "job_types": ["Full-time"],
        "location": "Berlin",
        "created_at": 1798021861,
    }
    raw.update(changes)
    return raw


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self.payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self.payload


class FakeSession:
    """Pretends to be the internet: returns the pages we give it."""

    def __init__(self, pages, status_code=200):
        self.pages = pages
        self.status_code = status_code
        self.requested_pages = []

    def get(self, url, params=None, timeout=None):
        page = params["page"]
        self.requested_pages.append(page)
        return FakeResponse({"data": self.pages.get(page, [])}, self.status_code)


def test_parse_job_cleans_the_fields():
    job = arbeitnow.parse_job(make_raw_job())

    assert job.source == "arbeitnow"
    assert job.job_id == "data-engineer-berlin-1"
    assert job.title == "Data Engineer (m/w/d)"
    assert job.company == "Example GmbH"
    assert job.remote is True
    assert job.posted_at == datetime(2026, 12, 23, 10, 31, 1, tzinfo=timezone.utc)


def test_parse_job_handles_missing_values():
    job = arbeitnow.parse_job(make_raw_job(location=None, tags=None, description=None))

    assert job.location == ""
    assert job.tags == []
    assert job.description == ""


def test_fetch_jobs_reads_all_pages_until_an_empty_one():
    session = FakeSession({1: [make_raw_job("a")], 2: [make_raw_job("b")]})

    jobs = arbeitnow.fetch_jobs(max_pages=5, session=session)

    assert [j.job_id for j in jobs] == ["a", "b"]
    assert session.requested_pages == [1, 2, 3]  # stopped after empty page 3


def test_fetch_jobs_respects_max_pages():
    session = FakeSession({p: [make_raw_job(str(p))] for p in range(1, 10)})

    arbeitnow.fetch_jobs(max_pages=2, session=session)

    assert session.requested_pages == [1, 2]


def test_fetch_jobs_removes_duplicates_across_pages():
    session = FakeSession({
        1: [make_raw_job("a"), make_raw_job("b")],
        2: [make_raw_job("b"), make_raw_job("c")],
    })

    jobs = arbeitnow.fetch_jobs(max_pages=2, session=session)

    assert sorted(j.job_id for j in jobs) == ["a", "b", "c"]


def test_fetch_page_raises_when_the_api_fails():
    session = FakeSession({}, status_code=500)

    with pytest.raises(requests.HTTPError):
        arbeitnow.fetch_page(1, session=session)
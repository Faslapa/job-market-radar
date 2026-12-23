import base64
from urllib.parse import quote

import pytest
import requests

from job_radar import ba


def make_raw_job(refnr="10001-1-S", title="Data Engineer (m/w/d)"):
    return {
        "referenznummer": refnr,
        "stellenangebotsTitel": title,
        "firma": "Example GmbH",
        "stellenlokationen": [{"adresse": {"ort": "Frankfurt am Main", "plz": "60311"}}],
        "datumErsteVeroeffentlichung": "2026-12-21",
    }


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
    """Pretends to be the BA API. pages = {(term, page): [jobs]}"""

    def __init__(self, pages, status_code=200):
        self.pages = pages
        self.status_code = status_code
        self.calls = []

    def get(self, url, headers=None, params=None, timeout=None):
        self.calls.append({"url": url, "headers": headers, "params": params})
        jobs = self.pages.get((params["was"], params["page"]), [])
        return FakeResponse({"ergebnisliste": jobs}, self.status_code)


def test_search_page_sends_key_and_search_term():
    session = FakeSession({("Data Engineer", 1): [make_raw_job()]})

    jobs = ba.search_page("Data Engineer", 1, session=session)

    call = session.calls[0]
    assert len(jobs) == 1
    assert call["url"].endswith("/pc/v6/jobs")
    assert call["headers"]["X-API-Key"] == "jobboerse-jobsuche"
    assert call["params"]["was"] == "Data Engineer"
    assert call["params"]["angebotsart"] == 1


def test_fetch_stops_when_a_page_is_not_full():
    full_page = [make_raw_job(f"id-{i}") for i in range(2)]
    session = FakeSession({("Data Engineer", 1): full_page, ("Data Engineer", 2): [make_raw_job("id-9")]})

    jobs = ba.fetch_raw_jobs(terms=["Data Engineer"], max_pages=5, size=2, session=session)

    assert len(jobs) == 3
    assert [c["params"]["page"] for c in session.calls] == [1, 2]  # page 2 had 1 < 2 jobs -> stop


def test_same_job_from_two_search_terms_is_kept_once():
    session = FakeSession({
        ("Data Engineer", 1): [make_raw_job("same")],
        ("Data Scientist", 1): [make_raw_job("same"), make_raw_job("other")],
    })

    jobs = ba.fetch_raw_jobs(terms=["Data Engineer", "Data Scientist"], max_pages=1, session=session)

    by_id = {j["referenznummer"]: j for j in jobs}
    assert sorted(by_id) == ["other", "same"]
    assert by_id["same"]["search_terms"] == ["Data Engineer", "Data Scientist"]


def test_search_page_raises_when_access_is_refused():
    session = FakeSession({}, status_code=403)

    with pytest.raises(requests.HTTPError):
        ba.search_page("Data Engineer", 1, session=session)


class FakeDetailsSession:
    """Pretends to be the details endpoint. descriptions = {refnr: text}; missing refnr -> HTTP 404."""

    def __init__(self, descriptions):
        self.descriptions = descriptions
        self.urls = []

    def get(self, url, headers=None, params=None, timeout=None):
        self.urls.append(url)
        for refnr, text in self.descriptions.items():
            if url.endswith(quote(base64.b64encode(refnr.encode()).decode(), safe="")):
                return FakeResponse({"stellenangebotsBeschreibung": text})
        return FakeResponse({}, status_code=404)


def test_fetch_description_uses_base64_id_on_v4():
    session = FakeDetailsSession({"10001-1002716922-S": "Python und SQL"})

    text = ba.fetch_description("10001-1002716922-S", session=session)

    assert text == "Python und SQL"
    assert session.urls[0].endswith("/pc/v4/jobdetails/MTAwMDEtMTAwMjcxNjkyMi1T")


def test_add_descriptions_skips_single_failures():
    jobs = [make_raw_job("a"), make_raw_job("b"), make_raw_job("missing")]
    session = FakeDetailsSession({"a": "text a", "b": "text b"})

    failed = ba.add_descriptions(jobs, session=session, pause=0)

    assert failed == 1
    assert [j.get("description") for j in jobs] == ["text a", "text b", None]


def test_add_descriptions_raises_when_most_fail():
    jobs = [make_raw_job("x"), make_raw_job("y")]

    with pytest.raises(RuntimeError):
        ba.add_descriptions(jobs, session=FakeDetailsSession({}), pause=0)

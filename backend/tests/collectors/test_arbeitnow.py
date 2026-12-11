from datetime import UTC, datetime

import httpx
import pytest

from app.collectors.arbeitnow import ArbeitnowCollector
from app.collectors.base import CollectorError
from app.models.enums import EmploymentType, Seniority, WorkMode
from tests.conftest import arbeitnow_routes, load_fixture, make_http


def collect(routes, config=None):
    collector = ArbeitnowCollector(make_http(routes), config or {})
    return collector, list(collector.fetch())


def test_fetches_all_pages_until_next_is_null():
    _, items = collect(arbeitnow_routes())
    assert len(items) == 5


def test_respects_max_pages():
    _, items = collect(arbeitnow_routes(), {"max_pages": 1})
    assert len(items) == 3


def test_stops_when_provider_repeats_the_same_page():
    page = {"data": load_fixture("arbeitnow_page1.json")["data"]}  # no links: provider ignores ?page
    _, items = collect({"/api/job-board-api": lambda _r: httpx.Response(200, json=page)}, {"max_pages": 5})
    assert len(items) == 3


def test_first_page_failure_raises():
    with pytest.raises(CollectorError):
        collect({"/api/job-board-api": lambda _r: httpx.Response(503)})


def test_later_page_failure_keeps_earlier_results():
    first = load_fixture("arbeitnow_page1.json")

    def handler(request):
        if request.url.params.get("page") == "1":
            return httpx.Response(200, json=first)
        return httpx.Response(500)

    collector, items = collect({"/api/job-board-api": handler})
    assert len(items) == 3
    assert collector.stats.failed_requests == 1


def test_normalizes_listing():
    collector = ArbeitnowCollector(make_http({}), {})
    raw = load_fixture("arbeitnow_page1.json")["data"][0]
    job = collector.normalize(raw)

    assert job.external_id == raw["slug"]
    assert job.company_name == "Example Software GmbH"
    assert (job.city, job.region, job.country) == ("München", "Bayern", "DE")
    assert job.work_mode == WorkMode.HYBRID  # "hybrid setup" in the description
    assert job.employment_type == EmploymentType.FULL_TIME
    assert job.seniority == Seniority.JUNIOR
    assert job.description_text.startswith("We are looking for a Frontend Developer")
    assert "<" not in job.description_text
    assert job.description_language == "en"
    assert job.published_at == datetime.fromtimestamp(1796993722, tz=UTC)
    assert job.salary_min is None and job.salary_max is None  # not provided: stays unknown
    assert "description" not in job.raw_payload


def test_missing_publication_date_is_none():
    collector = ArbeitnowCollector(make_http({}), {})
    job = collector.normalize(load_fixture("arbeitnow_page2.json")["data"][0])
    assert job.published_at is None
    assert job.work_mode == WorkMode.REMOTE
    assert job.country is None


def test_invalid_listing_raises_value_error():
    collector = ArbeitnowCollector(make_http({}), {})
    with pytest.raises(ValueError):
        collector.normalize(load_fixture("arbeitnow_page2.json")["data"][1])

import httpx
import pytest
from pydantic import ValidationError

from app.collectors.base import CollectorError
from app.collectors.greenhouse import GreenhouseCollector
from app.models.enums import WorkMode
from tests.conftest import greenhouse_routes, load_fixture, make_http


def test_collects_from_each_board_and_skips_failing_ones():
    routes = greenhouse_routes({"examplecorp": load_fixture("greenhouse_board.json"), "brokenco": 500})
    collector = GreenhouseCollector(make_http(routes), {"boards": ["examplecorp", "brokenco"]})
    items = list(collector.fetch())
    assert len(items) == 3
    assert collector.stats.failed_requests == 1
    assert "brokenco" in collector.stats.errors[0]


def test_all_boards_failing_raises():
    collector = GreenhouseCollector(make_http(greenhouse_routes({"a": 500})), {"boards": ["a"]})
    with pytest.raises(CollectorError):
        list(collector.fetch())


def test_no_boards_configured_raises():
    with pytest.raises(CollectorError):
        list(GreenhouseCollector(make_http({}), {}).fetch())


def test_rejects_unsafe_board_tokens():
    with pytest.raises(ValidationError):
        GreenhouseCollector(make_http({}), {"boards": ["../admin"]})


def test_normalizes_and_drops_recruiter_metadata():
    collector = GreenhouseCollector(make_http({}), {"boards": ["examplecorp"]})
    raw = {**load_fixture("greenhouse_board.json")["jobs"][0], "_board": "examplecorp"}
    job = collector.normalize(raw)

    assert job.external_id == "examplecorp:1001"
    assert job.title == "Software Engineer, Frontend (all genders)"
    assert (job.city, job.country) == ("München", "DE")
    assert job.description_text == "Join our frontend team. Hybrid working from our Munich office."
    assert job.work_mode == WorkMode.HYBRID
    assert job.published_at is not None and job.source_updated_at is not None
    assert job.tags == ["Engineering"]
    assert "metadata" not in job.raw_payload
    assert "placeholder" not in str(job.raw_payload).lower()


def test_falls_back_to_board_name_when_company_missing():
    board = {"jobs": [{"id": 1, "title": "Frontend Developer", "location": {"name": "Berlin"}}]}
    routes = {
        "/v1/boards/acme/jobs": lambda _r: httpx.Response(200, json=board),
        "/v1/boards/acme": lambda _r: httpx.Response(200, json={"name": "Acme Example"}),
    }
    collector = GreenhouseCollector(make_http(routes), {"boards": ["acme"]})
    raw = next(collector.fetch())
    assert collector.normalize(raw).company_name == "Acme Example"


def test_missing_publication_date():
    collector = GreenhouseCollector(make_http({}), {"boards": ["examplecorp"]})
    raw = {**load_fixture("greenhouse_board.json")["jobs"][2], "_board": "examplecorp"}
    job = collector.normalize(raw)
    assert job.published_at is None
    assert job.country == "DE"
    assert job.work_mode == WorkMode.REMOTE

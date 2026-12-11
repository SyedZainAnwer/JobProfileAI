import httpx
import pytest

from app.collectors.http import HttpClient, HttpRequestError


def client_for(responses: list, sleeps: list[float] | None = None) -> tuple[HttpClient, list[int]]:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        item = responses[min(len(calls) - 1, len(responses) - 1)]
        if isinstance(item, Exception):
            raise item
        return item

    sleep_log = sleeps if sleeps is not None else []
    return HttpClient(transport=httpx.MockTransport(handler), sleep=sleep_log.append, max_retries=2), calls


def test_retries_on_503_then_succeeds():
    sleeps: list[float] = []
    client, calls = client_for([httpx.Response(503), httpx.Response(200, json={"ok": True})], sleeps)
    assert client.get_json("https://example.test/") == {"ok": True}
    assert len(calls) == 2
    assert sleeps == [1.0]


def test_honours_retry_after_header_with_cap():
    sleeps: list[float] = []
    client, _ = client_for([httpx.Response(429, headers={"Retry-After": "999"}), httpx.Response(200, json={})], sleeps)
    client.get_json("https://example.test/")
    assert sleeps == [30.0]


def test_gives_up_after_max_retries():
    client, calls = client_for([httpx.Response(500)])
    with pytest.raises(HttpRequestError) as exc:
        client.get_json("https://example.test/")
    assert exc.value.status_code == 500
    assert len(calls) == 3  # first attempt + 2 retries


def test_does_not_retry_client_errors():
    client, calls = client_for([httpx.Response(404)])
    with pytest.raises(HttpRequestError):
        client.get_json("https://example.test/")
    assert len(calls) == 1


def test_network_error_is_wrapped():
    client, calls = client_for([httpx.ConnectError("boom")])
    with pytest.raises(HttpRequestError):
        client.get_json("https://example.test/")
    assert len(calls) == 3


def test_invalid_json():
    client, _ = client_for([httpx.Response(200, text="<html>")])
    with pytest.raises(HttpRequestError, match="not valid JSON"):
        client.get_json("https://example.test/")

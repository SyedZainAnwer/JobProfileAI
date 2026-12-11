"""Small HTTP wrapper for collectors: timeouts, retries with backoff, polite User-Agent."""

from __future__ import annotations

import contextlib
import logging
import time
from collections.abc import Callable
from typing import Any

import httpx

logger = logging.getLogger(__name__)

RETRY_STATUS = {429, 500, 502, 503, 504}
MAX_RETRY_AFTER_SECONDS = 30.0


class HttpRequestError(Exception):
    """A request failed after all retries (or with a non-retryable status)."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class HttpClient:
    def __init__(
        self,
        *,
        timeout: float = 20.0,
        max_retries: int = 3,
        user_agent: str = "JobPilotAI/0.1",
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        backoff_base: float = 1.0,
    ) -> None:
        self._client = httpx.Client(
            timeout=timeout,
            headers={"User-Agent": user_agent, "Accept": "application/json"},
            follow_redirects=True,
            transport=transport,
            # With an injected (test) transport, ignore proxy env vars so no real network is touched.
            trust_env=transport is None,
        )
        self._max_retries = max_retries
        self._sleep = sleep
        self._backoff_base = backoff_base

    def __enter__(self) -> HttpClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def get_json(self, url: str, params: dict[str, Any] | None = None) -> Any:
        attempt = 0
        while True:
            attempt += 1
            try:
                response = self._client.get(url, params=params)
            except httpx.TransportError as exc:
                if attempt > self._max_retries:
                    raise HttpRequestError(f"{type(exc).__name__} after {attempt} attempts") from exc
                self._backoff(attempt, None)
                continue

            if response.status_code in RETRY_STATUS and attempt <= self._max_retries:
                self._backoff(attempt, response.headers.get("Retry-After"))
                continue
            if response.status_code >= 400:
                raise HttpRequestError(f"HTTP {response.status_code}", status_code=response.status_code)
            try:
                return response.json()
            except ValueError as exc:
                raise HttpRequestError("Response was not valid JSON") from exc

    def _backoff(self, attempt: int, retry_after: str | None) -> None:
        delay = self._backoff_base * (2 ** (attempt - 1))
        if retry_after:
            with contextlib.suppress(ValueError):
                delay = max(delay, float(retry_after))
        delay = min(delay, MAX_RETRY_AFTER_SECONDS)
        logger.info("Retrying request in %.1fs (attempt %d)", delay, attempt)
        self._sleep(delay)

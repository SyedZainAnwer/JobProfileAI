"""Minimal Ollama client (local LLM). Structured output via JSON schema, validated with Pydantic.

The candidate profile is part of some prompts, so only local hosts are allowed unless OLLAMA_ALLOW_REMOTE is set.
"""

from __future__ import annotations

import json
import logging
from typing import TypeVar
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, ValidationError

logger = logging.getLogger(__name__)

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "host.docker.internal", "ollama"}

T = TypeVar("T", bound=BaseModel)


class LlmUnavailableError(Exception):
    """Ollama is not reachable, the model is missing, or the host is not allowed."""


class LlmOutputError(Exception):
    """The model answered, but not with valid JSON for the expected schema."""


class OllamaClient:
    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        timeout: float = 180.0,
        allow_remote: bool = False,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.allow_remote = allow_remote
        self._timeout = timeout
        self._transport = transport
        self._http: httpx.Client | None = None

    @property
    def _client(self) -> httpx.Client:
        # Created lazily, and only after the host check passed.
        if self._http is None:
            self._http = httpx.Client(
                base_url=self.base_url,
                timeout=httpx.Timeout(self._timeout, connect=3.0),
                transport=self._transport,
                trust_env=False,  # never route local LLM traffic through a proxy
            )
        return self._http

    @property
    def host_allowed(self) -> bool:
        host = urlparse(self.base_url).hostname or ""
        return self.allow_remote or host in LOCAL_HOSTS

    def status(self) -> dict[str, object]:
        """{reachable, model_available, error}; never raises."""
        if not self.host_allowed:
            return {"reachable": False, "model_available": False, "error": "OLLAMA_URL is not a local host."}
        try:
            response = self._client.get("/api/tags", timeout=3.0)
            response.raise_for_status()
            names = [m.get("name", "") for m in response.json().get("models", [])]
        except (httpx.HTTPError, ValueError) as exc:
            return {"reachable": False, "model_available": False, "error": type(exc).__name__}
        wanted = self.model if ":" in self.model else f"{self.model}:latest"
        return {"reachable": True, "model_available": wanted in names, "error": None}

    def chat_json(self, *, system: str, user: str, schema: type[T]) -> T:
        if not self.host_allowed:
            raise LlmUnavailableError("OLLAMA_URL is not a local host; set OLLAMA_ALLOW_REMOTE=true to allow it.")
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "format": schema.model_json_schema(),
            "stream": False,
            "think": False,
            "options": {"temperature": 0, "seed": 42},
        }
        try:
            response = self._client.post("/api/chat", json=payload)
        except httpx.HTTPError as exc:
            raise LlmUnavailableError(f"Ollama is not reachable at {self.base_url}.") from exc
        if response.status_code == 404:
            raise LlmUnavailableError(f"Model {self.model!r} is not available. Run: ollama pull {self.model}")
        if response.status_code >= 400:
            raise LlmUnavailableError(f"Ollama returned HTTP {response.status_code}.")
        try:
            content = response.json()["message"]["content"]
            return schema.model_validate(json.loads(content))
        except (KeyError, TypeError, ValueError, ValidationError) as exc:
            # Do not log the content: it may echo the profile or the job description.
            logger.warning("Ollama returned invalid structured output (%s)", type(exc).__name__)
            raise LlmOutputError("The model returned an invalid answer. Try again or use a larger model.") from exc

    def close(self) -> None:
        if self._http is not None:
            self._http.close()

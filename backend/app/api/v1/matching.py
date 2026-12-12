from __future__ import annotations

from flask import current_app
from flask_openapi3 import APIBlueprint, Tag

from app.ai.embeddings import embeddings_installed
from app.api.responses import ok
from app.schemas.matching import AiStatusOut, MatchingStatusOut, ProviderStatus
from app.services import matching_service, settings_service
from app.services.settings_service import MatchingSettings

bp = APIBlueprint("matching", __name__, url_prefix="/api/v1", abp_tags=[Tag(name="matching")])


def _embedding_status() -> ProviderStatus:
    settings = current_app.extensions["jobpilot_settings"]
    installed = embeddings_installed()
    detail = None
    if not settings.embeddings_enabled:
        detail = "Disabled (EMBEDDINGS_ENABLED=false)."
    elif not installed:
        detail = "sentence-transformers is not installed (pip install -r requirements-ml.txt)."
    return ProviderStatus(
        enabled=settings.embeddings_enabled,
        available=settings.embeddings_enabled and installed,
        model=settings.embedding_model,
        detail=detail,
    )


@bp.get("/matching/status", responses={200: MatchingStatusOut})
def matching_status():
    """How many visible jobs are scored against the current profile (the worker scores the rest)."""
    return ok(MatchingStatusOut(**matching_service.status(), embeddings=_embedding_status()))


@bp.get("/ai/status", responses={200: AiStatusOut})
def ai_status():
    """Availability of the local AI providers. Checks Ollama with a short timeout."""
    client = matching_service.ollama_client()
    try:
        llm = client.status()
    finally:
        client.close()
    detail = llm.get("error")
    if llm["reachable"] and not llm["model_available"]:
        detail = f"Model not installed. Run: ollama pull {client.model}"
    elif not llm["reachable"] and detail != "OLLAMA_URL is not a local host.":
        detail = "Ollama is not running."
    return ok(
        AiStatusOut(
            embeddings=_embedding_status(),
            llm=ProviderStatus(
                enabled=True,
                available=bool(llm["reachable"] and llm["model_available"]),
                model=client.model,
                detail=detail,
            ),
        )
    )


@bp.get("/settings/matching", responses={200: MatchingSettings})
def get_matching_settings():
    return ok(settings_service.get_matching_settings())


@bp.put("/settings/matching", responses={200: MatchingSettings})
def put_matching_settings(body: MatchingSettings):
    return ok(settings_service.save_matching_settings(body))

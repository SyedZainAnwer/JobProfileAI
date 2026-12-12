from __future__ import annotations

from flask_openapi3 import APIBlueprint, Tag

from app.ai.ollama import LlmOutputError, LlmUnavailableError
from app.analytics.ai_summary import summarize
from app.api.responses import ApiError, ok
from app.schemas.dashboard import AiSummaryBody, AiSummaryOut, StatsQuery
from app.services import dashboard_service, matching_service
from app.utils.time import utcnow

bp = APIBlueprint("dashboard", __name__, url_prefix="/api/v1/dashboard", abp_tags=[Tag(name="dashboard")])


@bp.get("/stats")
def get_stats(query: StatsQuery):
    """Job and application statistics, chart data and rule-based observations."""
    return ok(dashboard_service.stats(query.range))


@bp.post("/insights/ai", responses={200: AiSummaryOut})
def ai_summary(body: AiSummaryBody):
    """An AI-written summary of the statistics. Not stored; sentences the statistics do not support are removed."""
    now = utcnow()
    stats = dashboard_service.stats(body.range, now=now)
    try:
        result = summarize(matching_service.ollama_client(), stats, dashboard_service.profile_skills() or set())
    except LlmUnavailableError as exc:
        raise ApiError(503, "llm_unavailable", str(exc)) from exc
    except LlmOutputError as exc:
        raise ApiError(502, "llm_invalid_output", str(exc)) from exc
    return ok(AiSummaryOut(**result, generated_at=now))

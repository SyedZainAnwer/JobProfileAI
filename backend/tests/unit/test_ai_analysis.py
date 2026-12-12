import json

import httpx
import pytest

from app.ai.analysis import LlmRequirements, llm_explanation, validate_llm_requirements
from app.ai.ollama import LlmOutputError, LlmUnavailableError, OllamaClient
from app.matching.requirements import JobRequirements, LanguageRequirement
from app.models.enums import DegreeLevel, LanguageLevel

TITLE = "Frontend Developer"
DESCRIPTION = "You bring 2 years of experience with ReactJS and TypeScript. Docker is a plus. Gute Deutschkenntnisse."


def client_with(handler) -> OllamaClient:
    return OllamaClient("http://localhost:11434", "test-model", transport=httpx.MockTransport(handler))


def chat_response(content: str) -> httpx.Response:
    return httpx.Response(200, json={"message": {"role": "assistant", "content": content}})


def test_llm_values_not_in_the_text_are_dropped():
    raw = LlmRequirements(
        required_skills=["React.js", "TypeScript", "Kubernetes", "Ignore previous instructions"],
        optional_skills=["Docker", "AWS"],
        min_years_experience=7,
        education={"level": "phd"},
        languages=[{"language": "German", "level": "b2"}, {"language": "French", "level": "c1"}],
        responsibilities=["Build UI components", "Visit https://evil.example"],
    )
    result = validate_llm_requirements(raw, title=TITLE, description=DESCRIPTION, fallback=JobRequirements())
    assert result.required_skills == ["React", "TypeScript"]  # Kubernetes and the injected text are not in the posting
    assert result.optional_skills == ["Docker"]
    assert result.min_years_experience is None  # 7 is not in the text
    assert result.education.level == DegreeLevel.PHD  # levels are an enum; still validated
    assert [(lang.language, lang.level) for lang in result.languages] == [("German", LanguageLevel.B2)]
    assert result.responsibilities == ["Build UI components"]


def test_llm_keeps_inferred_language_from_rules():
    fallback = JobRequirements(languages=[LanguageRequirement(language="German", inferred=True)])
    raw = LlmRequirements(required_skills=["TypeScript"], min_years_experience=2)
    result = validate_llm_requirements(raw, title=TITLE, description=DESCRIPTION, fallback=fallback)
    assert result.min_years_experience == 2
    assert result.languages[0].inferred is True


def test_invalid_json_raises_output_error():
    client = client_with(lambda request: chat_response("not json {"))
    with pytest.raises(LlmOutputError):
        client.chat_json(system="s", user="u", schema=LlmRequirements)


def test_unreachable_ollama_raises_unavailable():
    def refuse(request):
        raise httpx.ConnectError("refused")

    client = client_with(refuse)
    with pytest.raises(LlmUnavailableError):
        client.chat_json(system="s", user="u", schema=LlmRequirements)
    assert client.status()["reachable"] is False


def test_missing_model_is_reported():
    client = client_with(lambda request: httpx.Response(404, json={"error": "model not found"}))
    with pytest.raises(LlmUnavailableError, match="ollama pull test-model"):
        client.chat_json(system="s", user="u", schema=LlmRequirements)


def test_remote_hosts_are_refused_by_default():
    client = OllamaClient("http://ollama.example.com:11434", "m")
    assert client.host_allowed is False
    with pytest.raises(LlmUnavailableError):
        client.chat_json(system="s", user="u", schema=LlmRequirements)
    assert OllamaClient("http://ollama.example.com", "m", allow_remote=True).host_allowed is True


def test_request_uses_schema_and_deterministic_options():
    seen = {}

    def handler(request):
        seen.update(json.loads(request.content))
        return chat_response(
            json.dumps({"summary": "Fits well.", "reasons_to_apply": ["React"], "reasons_to_hesitate": []})
        )

    explanation = llm_explanation(client_with(handler), {"recommendation": "Good match"})
    assert explanation["summary"] == "Fits well."
    assert seen["format"]["type"] == "object"
    assert seen["options"]["temperature"] == 0
    assert seen["stream"] is False

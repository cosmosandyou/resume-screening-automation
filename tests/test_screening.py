import json
from types import SimpleNamespace

import pytest
import openai

from screening import ScreeningError, screen_resume


def test_scores_and_flags_missing_email(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "rules")
    result = screen_resume("Python developer with 5 years of Flask and SQL.", {"required_skills": ["Python", "Flask"], "preferred_skills": ["SQL", "AWS"]})
    assert result["score"] == 90
    assert result["recommendation"] == "interview"
    assert result["missing_required_skills"] == []
    assert result["flags"] == ["missing_email"]


def test_missing_required_skill_reduces_score(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "rules")
    result = screen_resume("Recruiter email: alex@example.com", {"required_skills": ["Python", "Flask"]})
    assert result["score"] == 20
    assert result["missing_required_skills"] == ["Python", "Flask"]


def test_openai_response_is_validated_and_normalized(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    result = {"score": 80, "matched_required_skills": ["Python"], "missing_required_skills": [], "matched_preferred_skills": [], "rationale": "Python appears in the resume.", "email": "invented@example.com"}
    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kwargs: SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(result)))]))))
    monkeypatch.setattr(openai, "OpenAI", lambda: fake)
    output = screen_resume("Python developer without contact details", {"required_skills": ["Python"]})
    assert output["provider"] == "openai"
    assert output["recommendation"] == "interview"
    assert output["email"] is None
    assert output["flags"] == ["missing_email"]


def test_openai_rejects_malformed_response(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kwargs: SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{"score": 999}'))]))))
    monkeypatch.setattr(openai, "OpenAI", lambda: fake)
    with pytest.raises(ScreeningError, match="screening service failed"):
        screen_resume("Python developer", {"required_skills": ["Python"]})


def test_openai_requires_key(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ScreeningError) as error:
        screen_resume("Python developer", {})
    assert error.value.code == "ai_not_configured"


def test_unknown_provider_is_rejected(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "typo")
    with pytest.raises(ScreeningError) as error:
        screen_resume("Python developer", {})
    assert error.value.code == "invalid_provider"


def test_llm_rejects_skill_absent_from_resume(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    data = {"score": 80, "matched_required_skills": ["Python"], "missing_required_skills": [], "matched_preferred_skills": ["SQL"], "rationale": "Both skills are present."}
    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kwargs: SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(data)))]))))
    monkeypatch.setattr(openai, "OpenAI", lambda: fake)
    with pytest.raises(ScreeningError):
        screen_resume("Python developer", {"required_skills": ["Python"], "preferred_skills": ["SQL"]})


def test_ollama_response_path(monkeypatch):
    import io
    monkeypatch.setenv("AI_PROVIDER", "ollama")
    output = {"score": 70, "matched_required_skills": ["Python"], "missing_required_skills": [], "matched_preferred_skills": [], "rationale": "Python is listed."}
    payload = json.dumps({"message": {"content": json.dumps(output)}}).encode()
    monkeypatch.setattr("screening.urlopen", lambda *args, **kwargs: io.BytesIO(payload))
    result = screen_resume("Python developer", {"required_skills": ["Python"]})
    assert result["provider"] == "ollama"
    assert result["matched_required_skills"] == ["Python"]


def test_ollama_retries_invalid_output_without_accepting_unsupported_skills(monkeypatch):
    import io
    monkeypatch.setenv("AI_PROVIDER", "ollama")
    bad = {"score": 80, "matched_required_skills": ["Python"], "missing_required_skills": [], "matched_preferred_skills": ["SQL"], "rationale": "Both skills are present."}
    good = {**bad, "matched_preferred_skills": [], "rationale": "Python is present."}
    replies = iter([bad, good])
    calls = []
    def fake_urlopen(request, **kwargs):
        calls.append(json.loads(request.data))
        return io.BytesIO(json.dumps({"message": {"content": json.dumps(next(replies))}}).encode())
    monkeypatch.setattr("screening.urlopen", fake_urlopen)
    result = screen_resume("Python developer", {"required_skills": ["Python"], "preferred_skills": ["SQL"]})
    assert result["matched_preferred_skills"] == []
    assert len(calls) == 2
    assert len(calls[1]["messages"]) == 3
    assert calls[0]["format"]["properties"]["matched_required_skills"]["items"]["enum"] == ["Python"]
    assert calls[0]["format"]["properties"]["matched_preferred_skills"]["maxItems"] == 0


def test_ollama_stops_after_two_invalid_responses(monkeypatch):
    import io
    monkeypatch.setenv("AI_PROVIDER", "ollama")
    calls = []
    def fake_urlopen(*args, **kwargs):
        calls.append(1)
        return io.BytesIO(b'{"message":{"content":"not json"}}')
    monkeypatch.setattr("screening.urlopen", fake_urlopen)
    with pytest.raises(ScreeningError):
        screen_resume("Python developer", {"required_skills": ["Python"]})
    assert len(calls) == 2

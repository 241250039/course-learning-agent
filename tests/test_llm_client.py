from types import SimpleNamespace

import openai
import pytest

from src.llm_client import ModelError, call_model


def test_model_client_uses_one_request_and_reports_actual_model(monkeypatch):
    monkeypatch.setattr("src.llm_client.load_config", lambda: None)
    monkeypatch.setenv("LLM_API_KEY", "test-only-not-a-real-key")
    monkeypatch.setenv("LLM_BASE_URL", "https://test.invalid/v1")
    monkeypatch.setenv("LLM_MODEL", "configured-test")
    monkeypatch.setenv("LLM_TEMPERATURE", "0")
    observed = {}
    def create(**kwargs):
        observed["request"] = kwargs
        return SimpleNamespace(model="reported-test", choices=[SimpleNamespace(
            finish_reason="stop", message=SimpleNamespace(content="ok", tool_calls=[]))])
    class FakeClient:
        def __init__(self, **kwargs):
            observed["options"] = kwargs
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=create))
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
    monkeypatch.setattr(openai, "OpenAI", FakeClient)
    result = call_model([{"role": "user", "content": "test"}])
    assert result["model"] == "reported-test"
    assert observed["request"]["temperature"] == 0
    assert "tools" not in observed["request"]
    assert observed["options"]["max_retries"] == 0


def test_invalid_temperature_rejected_without_network(monkeypatch):
    monkeypatch.setattr("src.llm_client.load_config", lambda: None)
    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setenv("LLM_BASE_URL", "https://test.invalid/v1")
    monkeypatch.setenv("LLM_MODEL", "test")
    monkeypatch.setenv("LLM_TEMPERATURE", "nan")
    with pytest.raises(ModelError, match="LLM_TEMPERATURE"):
        call_model([{"role": "user", "content": "test"}])

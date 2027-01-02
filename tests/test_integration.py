import json

import pytest

from evaluation.backends import run_question
from evaluation.evaluate import evaluate
from src.agent import run_agent


def tool(name, arguments, identifier):
    return {"id": identifier, "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}


def test_real_retrieval_and_calculator_through_agent_with_scripted_model(monkeypatch):
    monkeypatch.setattr("src.agent.load_config", lambda: None)
    monkeypatch.setenv("MAX_TOOL_STEPS", "5")
    replies = iter([
        {"role": "assistant", "content": None, "model": "scripted-test", "tool_calls": [
            tool("search_materials", {"query": "注意力缩放系数", "top_k": 3}, "search")]},
        {"role": "assistant", "content": None, "model": "scripted-test", "tool_calls": [
            tool("calculate", {"expression": "1/sqrt(64)"}, "calc")]},
        {"role": "assistant", "content": "最终数值：0.125", "model": "scripted-test"},
    ])
    def call(messages, tools):
        assert all("model" not in message for message in messages)
        return next(replies)
    monkeypatch.setattr("src.agent.call_model", call)
    result = run_agent("查询公式并计算")
    assert result["status"] == "ok" and result["model_calls"] == 3
    assert result["model"] == "scripted-test"
    assert result["sources"]
    assert result["tool_calls"][1]["result"]["value"] == .125


def test_agent_error_status_not_counted_as_success(monkeypatch):
    monkeypatch.setattr("src.agent.run_agent", lambda *args, **kwargs: {
        "answer": "请配置 API", "status": "config_error", "sources": [], "tool_calls": [], "model_calls": 0})
    q = {"id": "test", "category": "calculation", "question": "3+4", "reference_answer": "7",
         "source": "test", "expected_tools": [], "grading": {"type": "numeric", "expected": 7}}
    result = evaluate([q], ["agent"])
    record = result["records"][0]
    assert record["status"] == "error" and record["backend_status"] == "config_error"
    assert record["score"] == 0


def test_failed_tool_propagates_without_fabricated_source(monkeypatch):
    monkeypatch.setattr("src.agent.load_config", lambda: None)
    replies = iter([
        {"role": "assistant", "content": None, "tool_calls": [tool("calculate", {"expression": "1/0"}, "bad")]},
        {"role": "assistant", "content": "除数不能为0"},
    ])
    monkeypatch.setattr("src.agent.call_model", lambda *args, **kwargs: next(replies))
    result = run_question("agent", "计算1/0")
    assert result["backend_status"] == "tool_error" and result["sources"] == []


def test_maximum_steps_disables_further_tools(monkeypatch):
    monkeypatch.setattr("src.agent.load_config", lambda: None)
    observed = []
    def response(messages, tools):
        observed.append(tools)
        return {"role": "assistant", "content": None, "tool_calls": [tool("calculate", {"expression": "1+1"}, str(len(observed)))]}
    monkeypatch.setattr("src.agent.call_model", response)
    result = run_agent("test", max_steps=1)
    assert result["status"] == "step_limit" and result["model_calls"] == 2
    assert observed[-1] is None


def test_corrected_tool_error_can_complete_successfully(monkeypatch):
    monkeypatch.setattr("src.agent.load_config", lambda: None)
    replies = iter([
        {"role": "assistant", "content": None, "tool_calls": [tool("calculate", {"expression": "1/0"}, "bad")]},
        {"role": "assistant", "content": None, "tool_calls": [tool("calculate", {"expression": "1+1"}, "fixed")]},
        {"role": "assistant", "content": "最终数值：2"},
    ])
    monkeypatch.setattr("src.agent.call_model", lambda *args, **kwargs: next(replies))
    result = run_agent("测试纠错")
    assert result["status"] == "ok"
    assert result["tool_calls"][0]["status"] == "error"
    assert result["tool_calls"][1]["status"] == "ok"


def test_nested_integer_powers_are_bounded():
    from src.tools import calculate
    result = calculate("((2**1000)**1000)**1000")
    assert not result["ok"] and "过大" in result["error"]

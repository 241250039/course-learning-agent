from pathlib import Path
import json

from streamlit.testing.v1 import AppTest
from evaluation.evaluate import evaluate

APP = Path(__file__).resolve().parents[1] / "app.py"


def test_demo_chat_and_clear_history():
    at = AppTest.from_file(str(APP), default_timeout=20).run()
    assert not at.exception
    at.selectbox[0].select("agent").run()
    at.chat_input[0].set_value("界面测试：查询后计算").run()
    assert not at.exception
    assert len(at.chat_message) == 2
    assert any("固定演示响应" in item.value for item in at.markdown)
    assert len(at.json) >= 2
    at.button[0].click().run()
    assert not at.exception and len(at.chat_message) == 0


def test_real_mode_explains_missing_backend_and_separates_history(monkeypatch):
    def missing(*args, **kwargs):
        raise NotImplementedError("test-only stub")
    monkeypatch.setattr("src.llm_client.call_model", missing)
    at = AppTest.from_file(str(APP), default_timeout=20).run()
    at.chat_input[0].set_value("demo").run()
    at.toggle[0].set_value(False).run()
    assert len(at.chat_message) == 0
    at.chat_input[0].set_value("真实问题").run()
    assert not at.exception
    assert any("尚未实现" in item.value for item in at.error)


def test_result_upload_and_chart():
    q = {"id": "ui-test", "category": "calculation", "question": "测试：3+4",
         "reference_answer": "7", "source": "测试", "expected_tools": [],
         "grading": {"type": "numeric", "expected": 7}}
    def runner(*args, **kwargs):
        return {"answer": "7", "model": "test-only", "model_calls": 1, "sources": [], "tool_calls": []}
    run = evaluate([q], ["direct", "rag", "agent"], runner=runner)
    at = AppTest.from_file(str(APP), default_timeout=20).run()
    at.file_uploader[0].set_value(("run.json", json.dumps(run).encode(), "application/json")).run()
    assert not at.exception and not at.error
    assert len(at.dataframe) == 1
    assert len(at.get("vega_lite_chart")) == 1

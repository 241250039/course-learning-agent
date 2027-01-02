import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

from evaluation.evaluate import evaluate

APP = Path(__file__).resolve().parents[1] / "app.py"


def start():
    return AppTest.from_file(str(APP), default_timeout=30).run()


def test_demo_chat_new_conversation_and_history():
    at = start()
    assert not at.exception
    at.chat_input[0].set_value("界面联调测试").run()
    assert not at.exception and len(at.chat_message) == 2
    assert any("固定演示响应" in item.value for item in at.markdown)
    at.button(key="new_chat").click().run()
    assert not at.exception and len(at.chat_message) == 0
    assert len(at.session_state["conversations"]) == 2
    history_button = next(button for button in at.button if str(button.key).startswith("conversation_"))
    history_button.click().run()
    assert not at.exception and len(at.chat_message) == 2


def test_real_mode_configuration_error_is_visible_and_no_api(monkeypatch):
    from src.llm_client import ModelError
    def missing(*args, **kwargs):
        raise ModelError("请在 .env 填写模型配置。")
    monkeypatch.setattr("src.agent.load_config", missing)
    at = start()
    at.chat_input[0].set_value("demo").run()
    at.toggle[0].set_value(False).run()
    assert len(at.chat_message) == 0
    at.chat_input[0].set_value("真实问题").run()
    assert not at.exception
    assert any("config_error" in item.value for item in at.warning)


def test_result_upload_and_chart():
    q = {"id": "ui-test", "category": "calculation", "question": "测试：3+4",
         "reference_answer": "7", "source": "测试", "expected_tools": [],
         "grading": {"type": "numeric", "expected": 7}}
    def runner(*args, **kwargs):
        return {"answer": "7", "model": "test-only", "model_calls": 1, "sources": [], "tool_calls": []}
    run = evaluate([q], ["direct", "rag", "agent"], runner=runner)
    at = start()
    at.radio(key="page").set_value("实验评测").run()
    at.file_uploader[0].set_value(("run.json", json.dumps(run).encode(), "application/json")).run()
    assert not at.exception and not at.error
    assert len(at.dataframe) == 1 and len(at.get("vega_lite_chart")) == 1


def test_material_library_and_real_local_search():
    at = start()
    at.radio(key="page").set_value("资料库").run()
    assert not at.exception
    at.text_input[0].set_value("缩放点积注意力")
    next(button for button in at.button if button.label == "检索资料").click().run()
    assert not at.exception and not at.error
    assert any("attention.md" in expander.label for expander in at.expander)

"""隔离用户的真实模型配置，离线测试不会意外调用付费接口。"""

from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolate_user_configuration(monkeypatch):
    for name in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"):
        monkeypatch.setenv(name, "")
    monkeypatch.setenv("LLM_TEMPERATURE", "0")
    monkeypatch.setenv("MAX_TOOL_STEPS", "5")
    monkeypatch.setenv("COURSE_DATA_DIR", str(Path(__file__).resolve().parents[1] / "data/samples"))

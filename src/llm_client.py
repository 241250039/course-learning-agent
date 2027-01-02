"""成员 A：封装模型 API、配置读取、工具定义和异常处理。"""

import os
from pathlib import Path
from urllib.parse import urlsplit


def _function(name, description, properties, required):
    return {
        "type": "function",
        "function": {
            "name": name, "description": description,
            "parameters": {
                "type": "object", "properties": properties,
                "required": required, "additionalProperties": False,
            },
        },
    }


TOOLS = [
    _function("search_materials", "检索课程资料、概念或公式，返回带出处的片段。",
              {"query": {"type": "string"},
               "top_k": {"type": "integer", "minimum": 1, "maximum": 10}}, ["query"]),
    _function("calculate", "计算数学表达式，例如 1/sqrt(64)。",
              {"expression": {"type": "string"}}, ["expression"]),
]


class ModelError(Exception):
    """对外只显示可操作的错误说明。"""


def load_config():
    try:
        from dotenv import load_dotenv
    except ImportError:
        raise ModelError("请先安装 python-dotenv。") from None
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def call_model(messages: list[dict], tools: list[dict] | None = None) -> dict:
    load_config()
    key, url, model = (os.getenv(k, "").strip() for k in
                       ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"))
    if not all((key, url, model)):
        raise ModelError("请在 .env 填写 LLM_API_KEY、LLM_BASE_URL 和 LLM_MODEL。")
    try:
        import openai
    except ImportError:
        raise ModelError("请先安装 openai。") from None

    options = {"tools": tools, "tool_choice": "auto"} if tools else {}
    try:
        temperature = float(os.getenv("LLM_TEMPERATURE", "0"))
        if not 0 <= temperature <= 2:
            raise ValueError
    except ValueError:
        raise ModelError("LLM_TEMPERATURE 应为 0 到 2 的数字。") from None
    try:
        deepseek = urlsplit(url).hostname == "api.deepseek.com"
    except ValueError:
        raise ModelError("请检查 LLM_BASE_URL 的地址格式。") from None
    if deepseek:
        mode = os.getenv("DEEPSEEK_THINKING", "disabled").strip().lower()
        if mode not in ("enabled", "disabled"):
            raise ModelError("DEEPSEEK_THINKING 只能填 enabled 或 disabled。")
        options["extra_body"] = {"thinking": {"type": mode}}
    if not (deepseek and mode == "enabled"):
        options["temperature"] = temperature
    try:
        with openai.OpenAI(api_key=key, base_url=url, timeout=40, max_retries=0) as client:
            response = client.chat.completions.create(
                model=model, messages=messages, **options)
        choice = response.choices[0]
        if choice.finish_reason in ("length", "content_filter"):
            raise ModelError("模型回答被截断或拦截，请缩短或调整问题。")
        message = choice.message
        if message.content is not None and not isinstance(message.content, str):
            raise ModelError("模型返回的文本格式无效。")
        if any(not c.id or not c.function.name or not isinstance(c.function.arguments, str)
               for c in message.tool_calls or []):
            raise ModelError("模型返回的工具请求格式无效。")
        calls = [{"type": "function", "id": c.id,
                  "function": {"name": c.function.name, "arguments": c.function.arguments}}
                 for c in message.tool_calls or []]
        answer = {"role": "assistant", "content": message.content, "model": response.model}
        # 带工具的请求需保留该字段供后续请求使用，不放入 run_agent 的展示结果。
        if deepseek and tools and getattr(message, "reasoning_content", None) is not None:
            answer["reasoning_content"] = message.reasoning_content
        if calls:
            answer["tool_calls"] = calls
        return answer
    except openai.AuthenticationError:
        raise ModelError("鉴权失败，请检查密钥与接口地址。") from None
    except openai.RateLimitError:
        raise ModelError("模型限流或额度不足，请稍后重试或检查额度。") from None
    except openai.APIConnectionError:
        raise ModelError("模型连接失败或超时，请检查网络和接口地址。") from None
    except openai.APIError:
        raise ModelError("模型请求失败，请检查模型名和工具调用支持。") from None
    except (AttributeError, IndexError, TypeError, ValueError):
        raise ModelError("接口配置或模型响应格式异常。") from None


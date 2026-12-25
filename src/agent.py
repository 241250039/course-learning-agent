"""成员 A：实现模型选择工具、执行工具、回传结果的循环。"""


def run_agent(question: str, max_steps: int = 5) -> dict:
    """计划返回 answer、sources、tool_calls，最多调用 max_steps 轮。"""
    raise NotImplementedError("Agent 主流程尚未实现")

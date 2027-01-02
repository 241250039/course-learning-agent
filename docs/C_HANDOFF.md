# 成员 C：使用与联调说明

## 已实现范围

- Streamlit 聊天界面：三种回答模式、演示/真实切换、会话隔离与清空。
- 回答、资料文件名/页码/片段、工具名称/参数/结果展示，以及会话 JSON 下载。
- 评测 JSON 查看、人工复核 CSV 导入、统计与正确率图、结果下载。
- 三种模式的批量评测入口，逐条保存记录，记录题库哈希、提交号、耗时、模型名称和调用数。
- 保守的数值自动评分、人工复核模板、真实结果汇总及 SVG 对照图。
- C 负责的 10 道题、逐题参考答案和评分标准，以及可公开的自编资料。

尚未完成整个项目的真实实验：A/B 仍需实现接口，补齐其余 20 道题，联调后运行正式实验、人工复核及截图。
当前不包含虚构的实验指标。演示响应是固定 UI 素材，不会针对问题生成答案。

## 本地使用

在仓库根目录创建/激活虚拟环境，然后：

```bash
python -m pip install -r requirements-c.txt
python -m streamlit run app.py
```

默认开启演示，不需要 API 密钥。三种模式均可查看，但返回的是固定脚本。
`requirements-c.txt` 只安装 C 所需依赖；全组联调时改用 `requirements.txt`。
关闭演示后真实调用 A/B；未实现会报错，不会悄悄用演示结果代替。
聊天记录只用于展示，当前每个问题独立处理，不实现上下文对话。

## A 需要对接的接口

`src.llm_client.call_model(messages, tools=None)` 应只执行一次模型请求，返回以下格式之一：

- `{"answer": "回答", "model": "实际模型名称"}`（推荐）；
- `{"content": "回答", "model": "实际模型名称"}`；
- 非空字符串（可运行，但模型名称记为 unreported）；
- OpenAI SDK 的 ChatCompletion 对象。

direct 与 rag 不传工具定义，`tools=None` 代表不启用模型工具调用。
由 A 负责 API 超时、配置读取、服务商兼容及参数设置。
如果一次封装调用内自动重试，需扩展模型调用计数约定；当前基线按一次请求统计。

`src.agent.run_agent(question, max_steps=5)` 返回：

```python
{
    "answer": "回答文本",
    "sources": [
        {"text": "引用正文", "source": "文件名", "page": None, "chunk_id": "片段编号", "score": 0.8}
    ],
    "tool_calls": [
        {"name": "calculate", "arguments": {"expression": "3+4"},
         "result": {"ok": True, "value": 7, "error": None}, "status": "ok"}
    ],
    "model_calls": 2,
    "model": "实际模型名称"
}
```

`model_calls` 必须是真实请求次数；未知时省略，C 会保留未知值，不拿工具记录数量代替。
工具执行失败也保留记录，但不要标为成功。页面只展示可见的工具执行记录，不要求模型内部推理。

所有实验模式使用相同模型、温度等生成配置；A 的 Agent 建议遵守相同最终答案约定。
纯数值题最后写独立一行 `最终数值：7`（不加单位或 Markdown）。
其他格式不会误判为错，而是进入人工复核。

## B 需要对接的接口

`src.retriever.search_materials(query, top_k=3)` 返回资料字典列表，字段与上方 sources 一致。
无结果返回空列表，不要编造来源；文本资料 page 为 None。
普通 RAG 由 C 的适配层固定检索一次，再调用 A 的模型接口。
Agent 自主调用 B 的工具由 A 负责，C 不代替 A 实现 Agent 循环。

计算工具仍按根 README 约定返回 ok/value/error，由 A 的 Agent 执行。
请将 `data/samples/course_notes.md` 纳入资料索引，且只索引资料目录。
**禁止将 evaluation/questions.json、参考答案、评测日志加入检索库。**

## C 的题目与评分

当前 `evaluation/questions.json` 有 C01–C10：4 道知识、3 道计算、3 道组合。
为达到全组 10/10/10 的目标，A/B 可共同补充 6 道知识、7 道计算、7 道组合，共 20 道。
使用不同 ID，保留相同字段结构。新题必须对应现有资料或明确的算术规则。

纯数值题：自动识别唯一的“最终数值”行或纯数字，按绝对/相对误差判断。
知识题：人工核对要点、事实与引用。组合题：人工同时核对答案、实际来源与成功工具执行。
expected_tools 是评测期望，不代表真的发生过调用，不能用于生成工具记录。
直接问答及普通 RAG 也使用同一任务标准；组合题明确要求执行工具，因此必须把答案正确性与完整任务要求区分说明。

人工复核为二元评分：全部满足该题 rubric 记 1，否则记 0。
自动通过的纯计算题不要求工具调用，评估的是数值正确率；组合题要求工具，是任务完成率。
正式评测前固定题库和评分规则，另建调试题，避免根据正式题调提示词。

## 批量评测

只验证整个导出流程，不调用 API：

```bash
python -m evaluation.evaluate run --demo
```

真实运行（需要 A/B 完成，可能产生模型 API 费用）：

```bash
python -m evaluation.evaluate run
```

可以先单独联调某种模式：

```bash
python -m evaluation.evaluate run --modes direct
```

每次在 results 下创建独立目录，包含：

- `run.json`：逐题问题、回答、来源、工具记录、状态、分数和元信息；
- `review_template.csv`：人工评分表，带参考答案与 rubric；
- `summary.csv`：按模式汇总的指标；
- `report.md`：报告及案例分析待填项；
- `comparison.svg`：仅真实运行生成，未完成评分的模式不画正确率。

逐题保存的 run.json 可用于排查中断；complete=false 表示未完整执行，不能当完整题库结果。
不自动恢复或重试，以免重复消耗 API；需要重新运行时使用新目录。
执行错误记 0 分并使命令返回非零退出码；错误日志隐藏供应商原始报错以免泄露密钥。

## 人工复核与报告

复制 review_template.csv 为 reviews.csv；保留 id/mode，填写 score（0 或 1）、reviewer、comment。
建议第二名成员交叉检查。执行错误不能被人工改成正确，演示记录不能评分。
带 BOM 的 CSV 可直接在常见电子表格软件打开。

```bash
python -m evaluation.evaluate report results/你的运行目录/run.json --reviews reviews.csv --output results/reviewed-01
```

输出选择新目录，保留原始记录。也可在网页“评测结果”中上传 run.json 和 reviews.csv 预览，并下载复核后 JSON。

指标口径：

- accuracy：全部题目评分完成后才给总正确率，执行错误在分母内计 0 分；
- graded_accuracy：仅已评分子集，不可替代总正确率；
- combined_completion_rate：组合题都复核后计算；
- execution_success_rate：成功返回有效回答的请求比例，不等于答案正确率；
- mean_success_seconds：只统计成功请求的耗时，必须同时报告执行成功率；
- mean_model_calls：仅统计成功请求中已报告的模型调用数，coverage 展示覆盖数。

记录模型名称不同或 unreported 时，不应声称已完成同模型公平对照。
小题库、单次调用、人工评分都有限制；提交报告需如实注明，不能预设 Agent 优于其他版本。

## 验证与提交前检查

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

测试只使用构造数据、固定演示或模拟接口，不产生 API 费用。
本次验证：Python 3.13.5、Streamlit 1.69.0、matplotlib 3.11.2、pytest 9.2.0；25 项测试通过。
包含文件上传后的结果表与图表分支、聊天演示、模式切换、清空记录及后端未实现提示。
批量演示导出成功；本地开发服务已启动验证。浏览器预览连接超时，因此没有完成浏览器截图检查。
团队目标环境 Python 3.11 仍需在最终联调时另行验证。
正式提交还需要：补齐姓名学号、确认资料公开许可、完成真实联调、扩充 30 题、
人工复核真实结果、选择失败案例、截图，并在 README 更新实际依赖版本和模型来源。
真实聊天记录和实验内容在公开前也应检查，避免包含密钥和私人资料。

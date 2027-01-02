# 课程学习辅助 Agent

## 小组成员与分工

| 姓名 | 学号 | 负责内容 |
|---|---|---|
| 成员 A（待填写） | 待填写 | 模型接口、Agent 主流程、工具调用与异常处理 |
| 成员 B（待填写） | 待填写 | 资料整理、文档切分与检索、来源标注、计算工具 |
| 成员 C（待填写） | 待填写 | Streamlit 界面、评测脚本、实验结果汇总与文档整合 |

每人准备 10 道评测题，补充本人模块的说明，并参与代码检查和最终运行验证。

## 项目背景与目标

本项目是“大模型技术基础”课程大作业，选取 toy agent 方向。
针对课程知识查询和公式计算场景，构建可以自主选择工具的学习助手，
通过检索课程资料、调用计算工具和整合工具结果回答问题。

**当前状态：C 的界面与评测模块已实现，A/B 的模型和工具仍待实现、联调。**
默认演示模式可以查看聊天、来源和工具记录，不调用模型。关闭演示后接入真实接口，不会自动回退演示。
已提供 C 的 10 道评测题和自编资料；尚无正式模型实验结果。
详细接口、评测和交接说明见 [成员 C 使用与联调文档](docs/C_HANDOFF.md)。

## 功能与实现状态

- 已实现：网页聊天、三种回答方式切换、来源/工具记录展示、会话隔离与导出。
- 已实现：三组对照评测入口、逐题记录、数值评分、人工复核、指标和图表导出。
- 已实现：评测 JSON 查看与复核 CSV 导入；演示数据排除正式统计。
- 待 A/B 实现：真实模型调用、资料检索、白名单计算和多步 Agent 循环。

首版支持 TXT、Markdown、可提取文字的 PDF；暂不处理扫描件 OCR，不训练模型。
演示问题：“查出资料中注意力缩放系数的定义，并计算维度为 64 时的系数。”

## 技术栈

| 模块 | 方案 |
|---|---|
| 运行环境 | Python 3.11（目标环境，待联调验证） |
| 界面 | Streamlit |
| 模型 | 支持工具调用的模型 API，具体供应商和模型待确定 |
| 文档读取 | pypdf，以及 Python 文本读取 |
| 检索 | scikit-learn，字符级 TF-IDF 与余弦相似度 |
| 日志与数据 | JSON / JSONL |
| 评测统计 | pandas、matplotlib |

## 系统设计与接口约定

处理流程：用户提问 → 模型选择工具 → 程序执行 → 结果返回模型 → 继续调用或生成回答。
默认最多允许 5 轮工具调用；界面可调整上限，由 A 的 Agent 执行约束。
界面显示工具执行记录，不要求输出模型内部推理过程。当前每道问题独立处理，聊天历史不作为模型上下文。

1. `search_materials(query, top_k=3)` 返回片段列表。每个片段包含
   `text`、`source`、`page`（无页码时为 null）、`chunk_id`、`score`。
2. `calculate(expression)` 返回 `{"ok": true, "value": 0, "error": null}`
   或 `{"ok": false, "value": null, "error": "错误说明"}`。
3. `run_agent(question, max_steps=5)` 返回 `answer`、`sources` 和 `tool_calls`。
   建议另外返回实际 `model` 和真实 `model_calls`；未报告调用次数会保留为未知。
4. `call_model(messages, tools=None)` 返回含 `answer` 或 `content` 的字典（推荐）、非空字符串或 ChatCompletion。
   `tools=None` 时不启用模型工具调用，基线封装应只执行一次模型请求。

接口实现前，A、C 可以按上述格式使用模拟数据同步开发。B 完成工具、A 完成模型接口后进行 Agent 联调；完整流程跑通后再执行正式评测。

## 目录结构

```text
course-learning-agent/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── app.py                  # C：聊天界面、来源/工具记录与评测结果查看
├── .streamlit/config.toml  # 页面主题
├── requirements-dev.txt   # 测试依赖
├── requirements-c.txt     # C 的独立运行依赖
├── pytest.ini
├── src/
│   ├── __init__.py
│   ├── llm_client.py       # A：模型调用封装
│   ├── agent.py            # A：Agent 循环
│   ├── retriever.py        # B：资料读取、切分与检索
│   └── tools.py            # B：计算工具
├── data/samples/           # 含可公开的自编 course_notes.md
├── evaluation/
│   ├── backends.py        # C：A/B 接口适配与独立演示
│   ├── core.py            # C：评分、人工复核和统计
│   ├── evaluate.py        # C：批量评测与报告命令
│   └── questions.json     # C01–C10；全组需补齐 30 题
├── docs/C_HANDOFF.md       # C 使用说明及接口交接
├── tests/                  # 离线评测逻辑与界面交互测试
└── results/                # 运行后生成，当前无正式结果
```

## 环境配置与运行

以下命令用于本地开发；C 的验证环境和范围见下方“验证”。完整模型依赖仍需 A/B 联调后确认。
在仓库根目录执行：

```bash
python -m venv .venv
```

Windows Git Bash 激活环境：

```bash
source .venv/Scripts/activate
```

Windows PowerShell 激活环境：

```powershell
.\.venv\Scripts\Activate.ps1
```

安装依赖并启动页面：

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

在 VS Code 资源管理器中复制 `.env.example` 为 `.env`，按所选服务填写配置。
界面与评测入口会尝试加载根目录 `.env`，默认演示不使用 API。
A 实现模型接口时需使用对应配置；真实模式下三种实验应保持同一模型和生成参数。
真实密钥只放本地，不能提交到公开仓库。

## 评测方案与实验结果

计划准备 30 道正式评测题：10 道资料问答、10 道计算题、10 道组合题。
题目字段包括 `id`、`category`、`question`、`reference_answer`、`source`、`expected_tools`、`grading`。
当前有 C 的 4 道知识、3 道计算、3 道组合题；A/B 需共同补齐其余 20 题。
只索引资料目录，不允许将题库、参考答案或评测日志加入检索库。
调试题与正式评测题分开，正式评测前固定题目和评分标准。

同一个模型比较三种方式：

| 版本 | 处理方式 |
|---|---|
| 直接问答 | 不提供检索和计算工具 |
| 普通 RAG | 固定检索后生成回答 |
| 完整 Agent | 模型自主选择并组合工具 |

记录正确率、组合任务完成率、平均耗时与模型调用次数。
计算题按数值误差判断，概念题按预先制定的要点评分，并交叉复核。
日志保留模型名称、参数、运行时间与评分依据。

知识题与组合题人工复核，纯数值题按明确的最终数值行评分；无法明确识别时进入人工复核。
全部评分结束前不输出总正确率。组合题完成率同时要求正确回答、实际引用和必要工具成功执行。
失败请求在总正确率中计 0 分；耗时只统计成功请求，需同时报告执行成功率。
模型调用数未知时不填 0，不以工具调用数代替。

```bash
# 演示运行：不调用 API，不产生正式评分
python -m evaluation.evaluate run --demo

# 真实运行：必须先完成 A/B 模块；可能产生 API 费用
python -m evaluation.evaluate run

# 复制生成的 review_template.csv，填写评分人、0/1 分数和依据，再生成新报告
python -m evaluation.evaluate report results/你的运行目录/run.json --reviews reviews.csv --output results/reviewed-01
```

每次运行在 results 创建独立目录，导出 run.json、summary.csv、review_template.csv、report.md。
真实运行另生成 comparison.svg。逐题保存记录，中断时可排查；不自动重试或续跑。
网页“评测结果”支持上传 run.json 查看及导入复核 CSV。

**当前没有正式模型实验结果；不能将演示记录、离线测试或接口未实现的报错当作模型效果。**

## 验证

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

离线测试覆盖评分、演示隔离、接口适配、错误计分、复核导入、报告与聊天交互。
不使用真实 API。完整三模式实验、30 题和真实页面截图需在 A/B 接入后完成。
已验证：Python 3.13.5、Streamlit 1.69.0、matplotlib 3.11.2、pytest 9.2.0，25 项测试通过。
Python 3.11 为团队目标环境，仍待最终联调验证；浏览器截图检查因预览连接超时未完成。
只开发 C 时可用 `python -m pip install -r requirements-c.txt` 安装独立依赖。

## 协作与提交

- 三人使用自己的 GitHub 账号提交代码，保持可追踪分工。
- 建议分别使用 `codex/agent-core`、`codex/retrieval-tools`、`codex/ui-evaluation` 分支，通过 Pull Request 检查后合并到 `main`。
- 开发前同步主分支；不要提交虚拟环境、真实密钥、无关大文件或未经允许公开的讲义。
- 提交课程作业前，确认公开仓库主分支可以按 README 在新环境中运行。
- 最终提交仓库链接至 Moodle。截止时间：2027 年 1 月 8 日 23:59。

## 参考资料与许可证

- [Streamlit 文档](https://docs.streamlit.io/)
- [scikit-learn 文档](https://scikit-learn.org/stable/)
- [pypdf 文档](https://pypdf.readthedocs.io/)
- 待补充：实际使用的模型名称、服务商、文档链接与适用条款。
- 待补充：参考论文、引用代码、预训练模型及数据来源与许可证。

本项目自身许可证待小组确定；公开仓库不等于已授予任意使用许可。
公开示例应使用自编或获得授权的资料。

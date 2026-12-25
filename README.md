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

**当前状态：已初始化项目框架，核心功能与实验尚未实现。**
当前页面只展示开发状态，不会调用模型。本文中的功能描述为实现计划，不代表已有实验结论。

## 计划功能

- 课程问答：检索指定资料，回答时展示文件名、PDF 页码或文本片段编号。
- 数值计算：通过白名单数学工具计算，避免直接执行任意代码。
- 多步任务：根据问题组合资料检索和计算工具。
- 网页展示：展示回答、资料来源、工具名称、参数、结果及状态。
- 异常处理：处理检索无结果、参数错误、模型接口失败和工具调用超限。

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
每次提问最多允许 5 轮工具调用；界面显示工具执行记录，不要求输出模型内部推理过程。

1. `search_materials(query, top_k=3)` 返回片段列表。每个片段包含
   `text`、`source`、`page`（无页码时为 null）、`chunk_id`、`score`。
2. `calculate(expression)` 返回 `{"ok": true, "value": 0, "error": null}`
   或 `{"ok": false, "value": null, "error": "错误说明"}`。
3. `run_agent(question, max_steps=5)` 返回 `answer`、`sources` 和 `tool_calls`。

接口实现前，A、C 可以按上述格式使用模拟数据同步开发。B 完成工具、A 完成模型接口后进行 Agent 联调；完整流程跑通后再执行正式评测。

## 目录结构

```text
course-learning-agent/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── app.py                  # C：界面入口，目前仅展示初始化状态
├── src/
│   ├── __init__.py
│   ├── llm_client.py       # A：模型调用封装
│   ├── agent.py            # A：Agent 循环
│   ├── retriever.py        # B：资料读取、切分与检索
│   └── tools.py            # B：计算工具
├── data/samples/           # 可公开的示例资料
├── evaluation/
│   ├── evaluate.py        # C：批量评测入口
│   └── questions.json     # 正式评测题，当前为空
└── results/                # 评测结果与图表，当前无结果
```

## 环境配置与运行

以下为计划使用的开发命令；依赖尚未安装验证，完成联调后需记录实际版本并固定依赖。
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

安装依赖并启动占位页面：

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

在 VS Code 资源管理器中复制 `.env.example` 为 `.env`，按所选服务填写配置。
目前代码尚未加载配置或调用 API；A 实现模型接口时需接入环境变量加载。
真实密钥只放本地，不能提交到公开仓库。

## 评测方案与实验结果

计划准备 30 道正式评测题：10 道资料问答、10 道计算题、10 道组合题。
题目字段包括 `id`、`category`、`question`、`reference_answer`、`source`、`expected_tools`。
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

**当前无实验结果，待实现后填写真实指标、截图和失败案例。**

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

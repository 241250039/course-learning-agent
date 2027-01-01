# 课程学习辅助 Agent

## 小组成员与分工

| 姓名 | 学号 | 负责内容 |
|---|---|---|
| 成员 A（待填写） | 待填写 | 模型接口、Agent 主流程、工具调用与异常处理 |
| 刘馨蔓 | 241250107 | 资料整理；文档读取、切分与 TF-IDF 检索；来源标注；计算工具；B 模块测试与 10 道评测题 |
| 成员 C（待填写） | 待填写 | Streamlit 界面、评测脚本、实验结果汇总与文档整合 |

每人准备 10 道评测题，补充本人模块的说明，并参与代码检查和最终运行验证。

## 项目背景与目标

本项目是“大模型技术基础”课程大作业，选取 toy agent 方向。
针对课程知识查询和公式计算场景，构建可以自主选择工具的学习助手，
通过检索课程资料、调用计算工具和整合工具结果回答问题。

**当前状态：B 负责的检索与计算模块已经实现，并通过 27 项单元测试；A 的模型接口/Agent 已有 `agent-core` 分支实现，C 的界面与评测尚未合并。**
当前 `feat/lxm` 分支的 `app.py` 仍是占位页面，尚未进行真实模型调用，因此还没有最终三组对照实验的准确率、耗时和截图。B 模块的实现、接口和验证细节见 [docs/module-b.md](docs/module-b.md)。

## 功能与当前实现

- 课程问答：检索指定资料，回答时展示文件名、PDF 页码或文本片段编号。B 已完成资料读取、切分、TF-IDF 检索和来源标注，A 负责模型生成。
- 数值计算：通过白名单数学工具计算，避免直接执行任意代码。B 已完成计算工具。
- 多步任务：根据问题组合资料检索和计算工具。A 负责 Agent 循环。
- 网页展示：展示回答、资料来源、工具名称、参数、结果及状态。C 负责界面。
- 异常处理：处理检索无结果、参数错误、模型接口失败和工具调用超限；A、B、C 分别处理自己模块的错误。

首版支持 TXT、Markdown、可提取文字的 PDF；暂不处理扫描件 OCR，不训练模型。
演示问题：“查出资料中注意力缩放系数的定义，并计算维度为 64 时的系数。”

默认检索 `data/samples/` 中项目组自编的四份课程复习资料，覆盖注意力、softmax/交叉熵、MoE 和 RAG。若要使用本机合法获取的课程讲义，可放到被 Git 忽略的 `data/private/`，再设置 `COURSE_DATA_DIR`；公开仓库不包含课程官方讲义。

## 技术栈

| 模块 | 方案 |
|---|---|
| 运行环境 | Python 3.11+；B 模块在 Python 3.12.14 上验证 |
| 界面 | Streamlit（C） |
| 模型 | 支持工具调用的模型 API，具体供应商和模型待确定（A） |
| 文档读取 | pypdf，以及 Python 文本读取（B） |
| 检索 | scikit-learn，字符级 TF-IDF 与余弦相似度（B） |
| 计算工具 | Python `ast` 白名单求值，不执行任意代码（B） |
| 日志与数据 | JSON / JSONL |
| 评测统计 | pandas、matplotlib；B 模块测试使用标准库 unittest |

## 系统设计与接口约定

处理流程：用户提问 → 模型选择工具 → 程序执行 → 结果返回模型 → 继续调用或生成回答。
每次提问最多允许 5 轮工具调用；界面显示工具执行记录，不要求输出模型内部推理过程。

1. `search_materials(query, top_k=3)` 返回片段列表。每个片段包含
   `text`、`source`、`page`（无页码时为 null）、`chunk_id`、`score`。
   `source` 是相对资料目录的路径；PDF 的 `page` 从 1 开始，Markdown/TXT 为 `null`；
   `chunk_id` 形如 `attention.md#chunk-1` 或 `sample.pdf#page-1-chunk-1`。
   没有相关片段时返回空列表，非法 `query` 或 `top_k` 会抛出 `ValueError`。
2. `calculate(expression)` 返回 `{"ok": true, "value": 0.125, "error": null}`
   或 `{"ok": false, "value": null, "error": "错误说明"}`。
   支持四则运算、乘方、括号、`sqrt`、`exp`、`log`、三角函数等白名单内容，
   完整清单和安全限制见 [docs/module-b.md](docs/module-b.md)。
3. `run_agent(question, max_steps=5)` 返回 `answer`、`sources` 和 `tool_calls`。

接口实现前，A、C 可以按上述格式使用模拟数据同步开发。B 的工具已完成，A 完成模型接口后进行 Agent 联调；完整流程跑通后再执行正式评测。

## 目录结构

```text
course-learning-agent/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── app.py                  # C：界面入口，目前仅展示初始化状态
├── docs/
│   └── module-b.md         # B：检索与计算模块说明
├── src/
│   ├── __init__.py
│   ├── llm_client.py       # A：模型调用封装
│   ├── agent.py            # A：Agent 循环
│   ├── retriever.py        # B：资料读取、切分、检索与来源标注
│   └── tools.py            # B：安全计算工具
├── data/
│   ├── samples/            # B：可公开的自编示例资料
│   └── private/            # 本机课程资料，已忽略，不提交
├── evaluation/
│   ├── evaluate.py        # C：批量评测入口
│   └── questions.json     # B01–B10 已加入，A/C 继续补充
├── tests/
│   ├── fixtures/sample.pdf
│   ├── test_retriever.py
│   ├── test_tools.py
│   └── test_evaluation_questions.py
└── results/                # 评测结果与图表
```

## 环境配置与运行

以下命令在仓库根目录执行。

创建虚拟环境并安装依赖：

```bash
python -m venv .venv
```

Windows PowerShell 激活环境：

```powershell
.\.venv\Scripts\Activate.ps1
```

Windows Git Bash 激活环境：

```bash
source .venv/Scripts/activate
```

安装依赖：

```bash
python -m pip install -r requirements.txt
```

在 VS Code 资源管理器中复制 `.env.example` 为 `.env`，按所选服务填写模型配置。
真实密钥只放本地，不能提交到公开仓库。`requirements.txt` 尚未锁定版本；最终提交前建议小组固定并记录已验证版本。

B 模块可以脱离模型和界面单独验证：

```bash
python -m unittest discover -v
python -m src.retriever --query "缩放点积注意力中的缩放系数是什么？" --top-k 3
python -m src.tools "1/sqrt(64)"
```

当前页面仍为占位页，启动命令如下（接入 A、C 的代码后才调用模型）：

```bash
python -m streamlit run app.py
```

默认检索 `data/samples/`。使用本机课程 PDF 时，可把它们放进 `data/private/`（已在 `.gitignore` 中忽略），然后设置资料目录：

```powershell
$env:COURSE_DATA_DIR = "D:\大模型技术基础课件"
python -m src.retriever --query "缩放点积注意力中的缩放系数是什么？" --top-k 3
```

`COURSE_DATA_DIR` 也可以写入本地 `.env`；A 的 `run_agent` 在调用工具前会加载 `.env`。
检索模块支持 TXT、Markdown 和带可提取文字的 PDF，不处理扫描件 OCR。
`data/private/` 中的课程资料不要提交到公开仓库。

## 评测方案与实验结果

计划准备 30 道正式评测题：10 道资料问答、10 道计算题、10 道组合题。
B 已准备 B01–B10，其中资料问答 4 道、计算题 3 道、组合题 3 道；A、C 各补充 10 道后由 C 汇总并固定题目和评分标准。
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

**当前验证结果：B 模块 27 项单元测试全部通过；在 4 份自编示例资料上，B 的 10 道题的预期来源均进入检索 top-3。**
这只能说明检索与计算工具本身可用，不是完整 Agent 的最终对照结果。
**当前无真实模型三组对照结果，待 A、C 合并后由 C 填入指标、截图和失败案例。**

## 协作与提交

- 三人使用自己的 GitHub 账号提交代码，保持可追踪分工。
- B 的改动已在 `feat/lxm` 分支；合并前请同步主分支并检查与其他成员接口是否一致。
- 建议 A、C 使用独立分支，通过 Pull Request 检查后合并到 `main`。
- 开发前同步主分支；不要提交虚拟环境、真实密钥、无关大文件、课程官方讲义或未经允许公开的数据。
- 提交课程作业前，确认公开仓库主分支可以按 README 在新环境中运行，并补全成员 A、C 的姓名、学号。
- 最终提交仓库链接至 Moodle。截止时间：2027 年 1 月 8 日 23:59。

## 参考资料与许可证

### 示例资料参考

- Ashish Vaswani et al. *Attention Is All You Need*. NeurIPS 2017.
  https://arxiv.org/abs/1706.03762
- Noam Shazeer et al. *Outrageously Large Neural Networks: The Sparsely-Gated
  Mixture-of-Experts Layer*. ICLR 2017. https://arxiv.org/abs/1701.06538
- William Fedus, Barret Zoph, Noam Shazeer. *Switch Transformers: Scaling to
  Trillion Parameter Models with Simple and Efficient Sparsity*. 2022.
  https://arxiv.org/abs/2101.03961
- Patrick Lewis et al. *Retrieval-Augmented Generation for Knowledge-Intensive
  NLP Tasks*. NeurIPS 2020. https://arxiv.org/abs/2005.11401

`data/samples/` 中四份 Markdown 是项目组自行撰写的复习提纲，不是课程官方讲义；引用论文的版权归原作者。

### 工具和库

- [Streamlit 文档](https://docs.streamlit.io/)
- [scikit-learn 文档](https://scikit-learn.org/stable/)
- [pypdf 文档](https://pypdf.readthedocs.io/)
- 待补充：实际使用的模型名称、服务商、文档链接与适用条款。
- 待补充：参考实现代码、预训练模型及数据来源与许可证。

本项目自身许可证待小组确定；公开仓库不等于已授予任意使用许可。
公开示例应使用自编或获得授权的资料。

# 课程学习辅助 Agent

## 小组成员与分工

| 姓名 | 学号 | 主要负责内容 |
|---|---|---|
| 徐逸茹（A） | 241250021 | 模型接口、Agent 循环、工具选择和异常处理 |
| 刘馨蔓（B） | 241250107 | 资料读取与检索、安全计算工具、公开示例资料、B01–B10 评测题 |
| 李雨昕（C） | 241250039 | 网页界面、评测与复核、实验结果展示、C01–C10 评测题及整体联调 |

I01–I10 为整合阶段补充的题目，未冒记为某位成员独立完成。
提交课程作业前请由三位成员核对分工和引用资料。

## 项目背景与功能

本项目是“大模型技术基础”课程大作业，选择 toy agent 方向。
面向课程概念查询、公式理解和数值计算，使用大模型选择本地资料检索和计算工具，
再根据工具返回结果组织有出处的回答。

已整合 A、B、C 的代码，包含：

- **学习问答**：ChatGPT 风格侧边栏、历史对话、底部输入、公式展示、资料出处与工具记录。
- **资料库**：浏览 Markdown、TXT、可提取文字 PDF，检索真实本地资料，不消耗模型 API。
- **三种模式**：直接问答、固定检索一次的普通 RAG、可多轮自主选择工具的完整 Agent。
- **评测与展示**：30 道题、逐题日志、数值评分、人工复核、CSV/Markdown/SVG 报告及网页查看。
- **本地演示**：固定脚本调用真实检索与计算工具，不需要 API；明确标注未调用模型，不计正式成绩。

**已完成离线测试、本地工具联调及多类真实功能案例；完整对照实验尚未完成。**
本地使用 DeepSeek 官方 API 的 deepseek-flash。用户提供的真实运行截图显示：注意力缩放系数为 0.125，模型调用 3 次、工具调用 2 次，页面耗时 13.34 秒。该单次案例仅证明流程可运行，不能代表题库准确率或平均耗时。随后仍需运行完整评测、人工复核并补充实验分析。
聊天历史用于查看与切换，每道问题独立发送给模型；当前不实现跨题对话记忆。

真实单次运行截图（仅作为功能示例，不代表整体评测）：

![真实 Agent 调用示例](docs/screenshots/live-agent-example.png)

## 快速运行（Windows PowerShell）

在项目根目录执行；路径根据本机实际情况调整：
本套固定依赖要求 **Python 3.12 或以上**，已在你的 Python 3.13.5 环境验证；旧版 Python 3.11 不适用。

```powershell
Set-Location 'D:\year3\first\largeModel\Lab\project\course-learning-agent'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

浏览器打开终端显示的本地地址，通常为 `http://localhost:8501`。
创建环境和安装依赖完成之前，请等待，不要提前执行下一条命令。
直接使用虚拟环境中的 Python，不需要激活脚本或修改 PowerShell 执行策略。

Git Bash 用户可使用：

```bash
cd /d/year3/first/largeModel/Lab/project/course-learning-agent
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

无模型配置时默认演示；真实模式绝不会自动回退为演示。
完整项目请安装 `requirements.txt`；`requirements-c.txt` 只列出界面和报告的部分依赖，不足以运行已整合的检索演示。

## 真实模型配置

若本地尚无 `.env`，复制 `.env.example` 为 `.env`：

```powershell
Copy-Item .env.example .env
```

已有配置时不要覆盖。用编辑器在 `.env` 中填写：

```dotenv
LLM_API_KEY=你的密钥
LLM_BASE_URL=服务商的OpenAI兼容接口地址
LLM_MODEL=支持工具调用的模型名称
LLM_TEMPERATURE=0
MAX_TOOL_STEPS=5
DEEPSEEK_THINKING=disabled
COURSE_DATA_DIR=
```

真实密钥只放本地，`.env` 已被 Git 忽略。网页不提供密钥输入或展示。
服务商和模型必须支持 Chat Completions 与工具调用；具体可用性需用自己的服务配置验证。
更改 `.env` 后重启应用，让环境变量重新加载。当前请求超时 40 秒，关闭自动重试；真实模式会产生 API 费用。
DeepSeek 地址使用原生兼容处理，思考开关仅对该服务生效，默认关闭。

## 系统设计与技术栈

```text
用户问题
  ├─ direct：模型直接回答
  ├─ rag：search_materials → 资料上下文 → 模型回答
  └─ agent：模型选择工具 → 执行 → 结果回传 → 继续调用或最终回答
```

| 模块 | 实现 |
|---|---|
| 语言与界面 | Python、Streamlit，使用原生控件与少量 CSS |
| 模型请求 | OpenAI SDK 调用兼容服务，统一模型配置 |
| 文档与检索 | pypdf；字符级 TF-IDF、余弦相似度、资料文件签名缓存 |
| 计算 | AST 白名单解释，不使用 eval；限定表达式长度、节点数、指数与整数规模 |
| 数据与结果 | JSON/JSONL 兼容结构、CSV、Markdown、matplotlib SVG |
| 测试 | pytest、Streamlit AppTest、模拟模型驱动真实本地工具联调 |

Agent 返回 `answer`、`sources`、`tool_calls`、`status`、`model_calls`、`model` 和耗时。
展示层和评测层保留 config_error/model_error/tool_error/step_limit 等失败状态，不把错误说明当成功回答。
模型允许在工具出错后修正参数重试，最终状态按每类工具最后一次执行判定，完整错误记录仍保留。
每轮可请求多个工具。轮数由界面值、本地配置及硬上限 10 共同限制；到上限后再请求一次仅生成答案，因此模型调用次数可能是轮数加一。

## 资料与目录

默认只索引 `data/samples` 中公开的自编资料；私有讲义放到忽略目录 `data/private`，
在 `.env` 设置 `COURSE_DATA_DIR=data/private` 后使用。扫描 PDF 不支持 OCR。
**不要将 evaluation、参考答案、实验日志或仓库根目录设置为检索目录。**
来源包含文件名、页码（PDF 从 1 开始）或片段编号，便于回查；来源存在不代表回答一定正确。

```text
app.py                    # 应用入口
ui/                       # 会话状态、回答组件、资料/评测页面、样式
src/agent.py              # A：多轮工具调用
src/llm_client.py         # A：模型接口与配置
src/retriever.py          # B：读取、切分、检索与缓存
src/tools.py              # B：白名单计算
data/samples/             # 5 份自编公开资料
evaluation/backends.py    # 三模式适配与无模型演示
evaluation/core.py        # 题库校验、评分、复核与指标
evaluation/evaluate.py    # 批量评测和报告命令
evaluation/questions.json # B 10题 + C 10题 + 整合补充10题
results/                  # 运行后生成的结果
tests/                    # 单元、界面和整合测试
docs/                     # 使用交接、B模块细节、设计与验证说明
```

## 实验与评测

题库按统一协议读取后分为知识、计算、组合各 10 道。保留 B 原始题目字段，在读取时兼容中文题型并补充明确评分规则。
补充题编号为 I01–I10，避免与组员原题混淆。正式实验前冻结题库与评分标准，用另外的问题调试提示词。

```powershell
# 演示流程：30题×3模式；不调用模型，所有记录排除正式成绩
.\.venv\Scripts\python.exe -m evaluation.evaluate run --demo

# 真实实验：先在本地配置 .env
.\.venv\Scripts\python.exe -m evaluation.evaluate run

# 只联调一种模式
.\.venv\Scripts\python.exe -m evaluation.evaluate run --modes agent
```

每次在 results 创建独立目录，保存 `run.json`、`review_template.csv`、`summary.csv` 和 `report.md`；
真实运行还生成 `comparison.svg`。记录题库哈希、提交号、实际模型名称、耗时、调用次数和工具执行结果。
执行错误计 0 分并返回非零退出码，未知调用次数保留 null。逐题保存记录，中断后可排查，但不自动续跑或重试。

纯数值题按唯一的 `最终数值：数值` 行或纯数字与容差比较；无法明确识别时转人工。
比例以 0–1 的小数表达。知识题、组合题人工评分，填写评分人和依据。
组合任务还要求实际来源以及成功的检索、计算记录，不能把工具期望列表当执行证据。

复制 `review_template.csv` 为 `reviews.csv`，填写 `score`（0/1）、`reviewer`、`comment`，随后：

```powershell
.\.venv\Scripts\python.exe -m evaluation.evaluate report results/你的运行目录/run.json --reviews reviews.csv --output results/reviewed-01
```

网页“实验评测”可导入 run.json 和复核 CSV，预览并下载复核结果。
全部题目评分前不报告总正确率；已评分子集正确率不能替代总正确率。
耗时统计只含成功请求，需同时报告执行成功率；模型调用数还要看覆盖率。
组合任务完成率与纯数值正确率口径不同，解释结果时必须说明。

**正式对照实验结果：待运行完整题库及人工复核。当前不提供虚构指标，也不把单次成功案例、脚本演示或单元测试当总体模型效果。**
提交报告时补充真实对照表、成功/失败案例、小题库与单次运行的局限，不预设 Agent 一定优于基线。

## 真实运行案例与截图核验

以下为小组在本地配置 deepseek-flash 后提供的运行截图，使用完整 Agent 模式。
截图按原样保存，未修改页面中的回答、耗时或工具记录。
这些材料用于验证具体功能，不是随机抽样测试，也不是30题三模式对照实验；不能据此计算总体准确率或平均性能。

### 核验汇总

| 案例 | 截图显示的结果 | 页面耗时（秒） | 模型调用次数 | 工具记录数 | 核验结论 |
|---|---|---:|---:|---:|---|
| 温度与 softmax 资料问答 | T增大分布变平坦，T减小分布更尖锐；引用softmax.md片段 | 3.22 | 2 | 2 | 回答要点及所展示的资料依据一致 |
| 纯计算 | (12+8)/5=4；calculate返回ok=true、value=4 | 1.57 | 2 | 1 | 数值与计算工具记录核验通过 |
| 检索＋计算组合 | d_k=64，缩放系数为0.125；显示引用与2条工具记录 | 3.07 | 3 | 2 | 答案、检索与计算记录及执行顺序核验通过 |
| 错误处理 | 1/0返回ok=false、value=null、“除数不能为0”；助手如实说明 | 2.32 | 2 | 1 | 符合预期的异常处理，不代表除零计算成功 |

上述耗时为各自单次页面读数，不能直接比较为稳定速度优劣。截图没有逐项展示温度等全部运行参数，不作为严格可复现性能基准。

### 1. 课程资料问答

问题：请检索课程资料，解释温度参数T如何影响softmax的输出分布，并标注资料文件名和片段编号。

核验：回答给出温度softmax公式，指出T越高分布越平坦、T越低分布越尖锐。
对于T趋近0，还说明最大logit并列时概率会在并列类别间分配。
数值示例exp(4)/(exp(4)+1)约为0.9820，与回答一致。
展开的softmax.md#chunk-1及chunk-2支持温度相关解释。
资料明确标注为小组自编复习提纲，并非课程官方讲义。

![资料问答的回答与引用](docs/screenshots/experiments/01-knowledge-answer.png)

![展开资料来源](docs/screenshots/experiments/01-knowledge-source.png)

### 2. 计算工具调用

问题：调用计算工具计算(12+8)/5，并给出最终数值。

核验：工具参数为`(12 + 8) / 5`，返回`ok=true`、`value=4`、`error=null`，与最终回答一致。
截图顶部存在重复问题气泡，保留原图；这不改变所展示的计算结果，但正式展示时可以另截一次更简洁的单次提问。

![计算参数、返回值与最终回答](docs/screenshots/experiments/02-calculation.png)

### 3. 资料检索与计算组合

问题：先检索注意力缩放系数公式，再调用计算工具计算d_k=64时的系数并标注来源。

核验：回答给出系数`1/sqrt(d_k)`，代入64后为`0.125`，引用attention.md和course_notes.md。
展开的工具记录显示`search_materials`执行成功，返回attention.md及片段编号。

补充截图展示第二条工具为`calculate`，参数`expression="1/sqrt(64)"`，返回`ok=true`、`value=0.125`、`error=null`，记录状态为`ok`、`step=2`。
结合前一张检索记录中的`step=1`及最终回答，可核验本例按“先检索、再计算”的顺序完成，计算结果与最终回答一致。
本结论仅针对该次截图案例，不代表完整题库或其他任务的成功率。

![组合任务的正确回答](docs/screenshots/experiments/03-combined-answer.png)

![第1步：成功检索课程资料](docs/screenshots/experiments/03-combined-tools.png)

![第2步：成功计算1/sqrt(64)，结果为0.125](docs/screenshots/experiments/03-combined-calculation.png)

### 4. 错误处理

问题：调用calculate计算1/0，若失败则说明原因，不编造数值。

核验：实际参数为`1/0`，工具返回`ok=false`、`value=null`和“除数不能为0”，记录状态为error。
助手说明除零在通常实数运算中无定义，没有给出伪造数值；页面保留tool_error提示，程序仍正常展示结果。
这证明预期的错误反馈流程有效，不是一次成功得到数值的运算。

![除零错误与如实反馈](docs/screenshots/experiments/04-error-handling.png)

### 当前局限

- 材料仅覆盖四种功能场景，没有完成题库准确率、人工评分或三模式公平对照。
- 部分截图含浏览器工具栏或截图工具通知；不影响主要结论，但正式展示可以重截网页区域以改善观感。
- 真实API返回存在波动，单次成功不能保证所有课程问题都能正确处理。


## 验证与协作

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

离线测试隔离用户配置，不调用真实模型；验证检索、PDF、计算、Agent 协议、界面、评分和报告。
已验证环境：Windows、Python 3.13.5；具体依赖已固定在 requirements 文件。
界面使用内置浏览器检查桌面与 390px 手机宽度；设计参考与实际差异见 [设计验证说明](docs/DESIGN_REVIEW.md)。
详细运行和接口说明见 [整合交接](docs/C_HANDOFF.md)，B 的细节见 [B 模块说明](docs/module-b.md)。

整合保留 `agent-core` 与 `feat/lxm` 的提交历史，并保存原 C 模块提交。
请在整合分支检查后通过 Pull Request 合入 main；提交课程作业前，确认公开仓库主分支可从新环境复现。
最终向 Moodle 提交公开仓库链接。课程截止时间：2027 年 1 月 8 日 23:59。

## 参考资料与许可

- [Attention Is All You Need](https://arxiv.org/abs/1706.03762)
- [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks](https://arxiv.org/abs/2005.11401)
- [Switch Transformers](https://arxiv.org/abs/2101.03961)
- [Streamlit](https://docs.streamlit.io/)、[scikit-learn](https://scikit-learn.org/stable/)、[pypdf](https://pypdf.readthedocs.io/)、[OpenAI Python SDK](https://github.com/openai/openai-python)

公开示例资料为小组自编内容，并非教师讲义。第三方依赖分别遵循其包内许可证，本项目未将其代码复制入仓库。
项目自身许可证待小组决定；公开不等于已授予任意使用许可。实际模型的服务商、模型名称、服务条款及引用信息需在真实实验后补充。

实际模型调用来源：[DeepSeek 官方 API 文档](https://api-docs.deepseek.com/zh-cn/quick_start/your_first_api_call/)，模型标识为 deepseek-flash；项目调用托管 API，不分发模型权重。使用须遵守服务商适用条款。

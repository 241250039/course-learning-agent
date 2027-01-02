# B 模块说明：资料检索与安全计算工具

## 1. 负责内容

本组选题是“基于工具调用的课程学习辅助 Agent”。B 负责系统中两块与资料和数值有关的工具：

1. 读取课程资料，按片段切分，建立字符级 TF-IDF 索引，检索后返回带出处的片段；
2. 用安全的表达式求值器完成常见数学计算，供 Agent 在公式代入、比例计算和困惑度计算等场景调用。

对应的文件是 `src/retriever.py`、`src/tools.py`、`data/samples/`、`tests/` 和 `evaluation/questions.json` 中的 B01–B10。A 负责模型接口和 Agent 循环，C 负责界面和评测集成；B 的两个函数按照 README 中的接口约定提供数据，不直接调用模型或网络。

## 2. 数据流与文件组织

```text
课程资料（Markdown / TXT / PDF）
        │
        ▼
load_documents   读取文件与 PDF 页，保存 source、page、text
        │
        ▼
split_text       按字符数切分，优先在句末或换行处断开，保留重叠
        │
        ▼
build_index      字符级 TF-IDF 矩阵
        │
        ▼
search_materials 返回 text、source、page、chunk_id、score
        │
        ▼
A 的 Agent 把片段交给模型，并在回答中标注来源
```

- `data/samples/` 是随公开仓库提交的自编示例资料，覆盖缩放点积注意力、softmax/温度/交叉熵/困惑度、MoE 和 RAG。
- `data/private/` 被 `.gitignore` 忽略，可用于放本机课程 PDF、讲义等不宜公开的资料。
- 如果不设置环境变量，默认检索 `data/samples/`。设置 `COURSE_DATA_DIR` 后，默认改用该目录；也可以在测试或脚本中显式传入 `data_dir`。

示例资料不是课程官方讲义。它们由项目组自行撰写，并给出参考论文链接，便于在公开仓库中演示，同时避免把未获授权的课程资料上传到 GitHub。

## 3. 读取与来源标注

`load_documents(data_dir)` 返回文档级列表，每项包含：

```python
{"source": "attention.md", "page": None, "text": "..."}
```

- 支持 `.md`、`.txt`、`.pdf`，扩展名大小写不敏感，递归读取子目录。
- 以 `.` 开头的隐藏文件、隐藏目录和其他扩展名会被忽略。
- TXT/Markdown 优先按 UTF-8（含 BOM）读取，失败时尝试 GB18030，最后用替换字符兜底。
- PDF 通过 `pypdf` 逐页抽取文本，`page` 从 1 开始；Markdown/TXT 没有页码，`page` 为 `None`。
- `source` 始终是相对于资料目录的 POSIX 风格路径，例如 `nested/softmax.txt`。
- 空白、换行和控制字符会被规范化，避免 PDF 抽取结果污染索引。
- 已加密、损坏或没有可提取文本的 PDF 会被跳过并记录警告，不会让整个检索流程崩溃；扫描版 PDF 不做 OCR。
- PDF 依赖缺失时会抛出明确的 `RuntimeError`，提示安装 `pypdf`。

每个片段还会生成稳定的 `chunk_id`：文本文件为 `attention.md#chunk-2`，PDF 为 `example.pdf#page-3-chunk-1`。`page` 和 `chunk_id` 一起用于引用定位。

## 4. 切分策略

`split_text(text, chunk_size=500, overlap=80)` 采用按字符数计数的方式：

- 每个片段最多 500 个字符（`chunk_size`）。
- 相邻片段的目标重叠量约为 80 个字符（`overlap`），降低答案刚好落在切分边界另一侧的概率；对齐句末、换行并跳过空白后，实际重叠量可能略多或略少。
- 尽可能在 `。！？；.!?;` 或换行处结束当前片段；如果句末/换行在允许范围内，优先切在自然边界，避免把句子或 Markdown 标题截断。
- 重叠区的起点也尽量对齐到前一个句末或换行处，避免片段从词中间开始，便于阅读和引用。
- `overlap=0` 时不做重叠；非法参数（非正整数、`overlap >= chunk_size` 等）会抛出 `ValueError`。

选择字符而不是 token 计数，是因为本项目的资料以中文为主，且不需要引入额外的分词器。对很长的文档，增大 `chunk_size` 会减少片段数，但会降低定位精度；500/80 是在示例资料上的默认折中。

## 5. TF-IDF 检索

`RetrievalIndex` 用 `scikit-learn` 的 `TfidfVectorizer` 建立索引：

```python
TfidfVectorizer(
    analyzer="char",
    ngram_range=(1, 2),
    lowercase=True,
    sublinear_tf=True,
)
```

- 使用字符 1–2 gram，既能匹配中文词内部的字，又能匹配局部词组，不需要中文分词依赖。
- 查询和片段都在同一个向量空间中转换成 TF-IDF 向量，使用余弦相似度（L2 归一化后的点积）排序。
- 只返回得分大于 0 的片段，所以没有相关结果时返回空列表，而不是硬凑 `top_k` 条。
- `top_k` 必须是 1–10 的整数；默认 3。排序分数相同则保持索引顺序，保证结果可复现。
- 索引在进程内缓存，并按文件列表、修改时间和文件大小生成签名；资料增删改后，下一次检索会自动重建索引。测试或替换资料时也可以调用 `clear_index_cache()`。

检索是纯词面匹配，不包含语义向量或 reranker。对于“同一个意思但用词完全不同”的问题，效果会低于 embedding 检索；它的优点是依赖少、可解释、运行快，且适合课程资料规模不大时的基线。

## 6. 安全计算工具

`calculate(expression)` 使用 Python `ast` 解析表达式后递归求值，不使用 `eval`，也不允许访问对象属性、导入模块或执行任意代码。返回结构固定为：

```python
{"ok": True, "value": 0.125, "error": None}
{"ok": False, "value": None, "error": "除数不能为 0"}
```

支持的内容：

- 数字字面量、括号、一元正负号；
- 加、减、乘、除、整除、取模、乘方；
- 常量 `pi`、`e`、`tau`；
- 函数 `sqrt`、`abs`、`round`、`min`、`max`、`floor`、`ceil`、`sin`、`cos`、`tan`、`asin`、`acos`、`atan`、`exp`、`log`、`ln`、`log10`、`log2`；
- 常见数学写法：`×`、`÷`、`^`（按乘方处理）、全角数字/括号、`π`。

安全边界：

- 表达式最长 500 个字符，AST 节点最多 100 个；
- 乘方指数绝对值不超过 1000，避免 `2 ** 10000000` 一类资源耗尽；
- 结果必须是有限实数；复数、NaN、Inf 会返回错误；
- 除零、定义域错误、参数数量或类型错误、语法错误都会转换成可读的中文错误；
- 未在本模块白名单中的变量、函数和 AST 节点一律拒绝。

该工具不会自动执行任何 shell、文件或网络操作。测试中尝试通过表达式调用 `__import__` 和写文件，均被拒绝且文件没有被创建。

## 7. 对 Agent 提供的接口

```python
search_materials(query: str, top_k: int = 3) -> list[dict]
calculate(expression: str) -> dict
```

`search_materials` 的每个结果包含五个字段：

| 字段 | 含义 |
|---|---|
| `text` | 片段正文 |
| `source` | 资料相对路径 |
| `page` | PDF 页码（1 起），文本文件为 `None` |
| `chunk_id` | 片段稳定标识 |
| `score` | 查询与片段的 TF-IDF 余弦得分 |

A 的 Agent 在工具循环中调用这两个函数，把结果序列化后回传给模型；B 不负责模型调用和提示词。按 A 当前分支的接口，Agent 会检查返回字段是否齐全，并把 `search_materials` 的空结果当作“没有相关资料”。因此，B 返回的字段名、`ok/value/error` 结构和数据类型必须保持稳定，测试会覆盖这一点。

## 8. 验证

在项目根目录执行：

```bash
python -m unittest discover -v
```

当前共有 27 项测试，覆盖：

- 切分长度、重叠、句末边界和参数校验；
- Markdown/TXT 读取、隐藏/不支持文件过滤、嵌套路径和来源标注；
- TF-IDF 相关片段排序、空结果、`top_k` 校验和缓存失效；
- PDF 文本抽取、中文内容、页码和 `chunk_id`；
- 计算器的正常公式、函数、Unicode 输入、错误信息和安全限制；
- B 的 10 道评测题结构、数值参考答案，以及每道题的预期来源能否进入检索 top-3。

测试使用的 PDF fixture 是一页由项目组自行生成的英文/中文短文档，位于 `tests/fixtures/sample.pdf`。

模块也可以脱离模型单独演示：

```bash
python -m src.retriever --query "缩放点积注意力中的缩放系数是什么？" --top-k 3
python -m src.tools "1/sqrt(64)"
```

当前在 4 份自编示例资料上，B 的 10 道题的预期来源都能进入 top-3；这属于检索链路冒烟结果，不是三组 Agent 对照实验的最终指标。

## 9. B 准备的评测题

`evaluation/questions.json` 中的 B01–B10 由 B 准备：

| 类别 | 题号 | 主要考察点 |
|---|---|---|
| 资料问答 | B01–B04 | 缩放系数、温度、MoE 负载均衡、RAG 来源与提示词注入 |
| 计算题 | B05–B07 | 缩放系数、困惑度、MoE 激活参数比例 |
| 组合题 | B08–B10 | 先检索定义/关系，再代入数值计算 |

题目字段为 `id`、`category`、`question`、`reference_answer`、`source`、`expected_tools`。A、C 各补充 10 道后，由 C 汇总为最终的 30 道题并固定评分标准。

## 10. 已知限制与可扩展方向

- 不做扫描件 OCR，也不能保证复杂表格、公式图片或双栏 PDF 的阅读顺序；
- 字符级 TF-IDF 只看词面，不能处理同义改写；可扩展为中文分词 + BM25、句向量或混合检索；
- 没有 reranker、查询改写和答案忠实度检查；这些需要结合 A 的 Agent 和 C 的评测一起评估；
- 计算器只支持标量数值表达式，不做符号化简、单位换算、矩阵运算或绘图；
- 计算器不支持关键字参数和变量定义，且函数名为小写；
- 示例资料是自编小文档，不能代替课程官方讲义；用于正式实验前应换成本地合法获取的课程资料，并重新检查引用粒度。

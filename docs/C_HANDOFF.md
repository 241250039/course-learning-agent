# 整合交接与 C 模块使用

当前入口为 `app.py`，前端组件在 `ui/`；底层调用 A 的 Agent 和模型接口、B 的真实检索和计算。
旧版仅有 C 占位界面的说明已更新，不再需要等待 A/B 接口实现。

## 运行与配置

使用根 README 的 PowerShell 命令安装完整 `requirements.txt` 并启动。
无模型配置时默认演示，固定“注意力缩放系数”案例由脚本调用真实本地工具，但不调用模型、不评估模型能力。
真实模式从本地 `.env` 读取 API 地址、模型名和密钥；修改后重启应用。

页面包括学习问答、资料库、实验评测。新对话、历史切换、模式切换、演示/真实隔离和导出可直接操作。
模式变化会创建新会话，防止模拟内容混入真实会话；历史只保留在当前浏览器会话中，不持久化到磁盘。
每道问题独立处理，不把历史对话发送给模型。

## 三种模式

- direct：`src.llm_client.call_model(messages, tools=None)`，单次请求，关闭自动重试。
- rag：`src.retriever.search_materials(question, top_k=3)`，将片段作为数据交给同一模型回答。
- agent：`src.agent.run_agent(question, max_steps=5)`，由模型选择检索和计算，可多轮执行。

Agent 输出 `status` 不能丢弃。只有 ok 计成功，config_error/model_error/tool_error/step_limit 等均记执行失败；
来源、工具执行结果与错误说明仍保留，便于分析。工具纠错后的状态以该工具最后一次执行为准。
真实模型名来自接口响应，不用本地配置值冒充实际返回模型。
模型元信息不回传为下一轮 assistant 消息的额外字段。

## 资料和题库

默认 data/samples 共有 5 份自编资料。`COURSE_DATA_DIR` 可指向本地私有资料，但不会自动合并两个目录。
根 README 和 docs/module-b.md 中有检索参数、PDF 页码、缓存等说明。

30 道题的来源：B01–B10 原样保留；C01–C10 保留原 C 题；I01–I10 为整合时补充。
B 原题用中文题型且没有 grading，C 的校验器读取时转换为统一题型并应用显式评分规则，不修改 B 题目的内容。
统一后的知识、计算、组合各 10 道。参考答案和题库只能供评测，不能加入检索索引或模型提示。

纯数值自动判分不从推导中的任意数字提取答案，无法唯一识别最终值就留给人工。
知识题和组合题用逐题 rubric 人工核对。组合题还检查真实来源和工具执行，不以模型自述代替日志。
expected_tools 只是题目规范，不是执行记录。

## 评测与复核

```powershell
.\.venv\Scripts\python.exe -m evaluation.evaluate run --demo
.\.venv\Scripts\python.exe -m evaluation.evaluate run
```

第一条仅演示，可验证 90 条记录的导出；第二条须配置模型，可能产生 API 费用。
各模式使用同一模型、生成参数和正式题集。生成参数与返回模型名必须记录并核对，不能把模型不同的结果说成公平对照。

每次保存独立结果目录。run.json 有 complete、planned_records 等字段；中断或未结束的运行不能当完整题库结果。
导出 CSV 默认带 UTF-8 BOM，便于电子表格软件读取；来自模型的公式样式文本会转义。
复制复核模板，填写 score/reviewer/comment 后，用 report 子命令生成新目录，保留原始文件。
网页也支持上传评测 JSON 与复核 CSV，导出更新后的 JSON。

统计口径：

- accuracy：全部记录评分后才计算；执行错误作为 0 分计入分母。
- graded_accuracy：仅已评分记录，不能代表总正确率。
- execution_success_rate：成功返回有效结果的比例，不等于答案正确率。
- combined_completion_rate：所有组合题复核后计算。
- mean_success_seconds：只统计成功请求，需与成功率共同解释。
- mean_model_calls：仅含已报告次数的成功请求，另列 coverage，未知时不假装是 0。

## 验证边界与最终待办

测试通过模拟模型驱动真实检索和计算工具，覆盖限轮、错误恢复、响应适配、PDF、评分、复核和界面交互。
测试会隔离本地真实配置，防止无意产生 API 费用。
浏览器已检查聊天输入、真实资料检索、来源和工具记录、桌面及手机布局。

仍需小组完成：填写姓名学号；在本地填写模型配置；运行真实实验并人工复核；
根据真实结果补充对照分析、失败案例和实际服务商许可信息。当前没有付费模型效果成绩。

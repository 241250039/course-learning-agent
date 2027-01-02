"""成员 C：学习助手界面与评测结果查看器。"""

import copy
import json
from pathlib import Path

import streamlit as st

from evaluation.backends import MODES, public_error, run_question
from evaluation.core import apply_reviews, csv_text, review_template, summarize, validate_run

ROOT = Path(__file__).resolve().parent
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

st.set_page_config(page_title="课程学习助手", page_icon="📚", layout="wide")


def show_result(result):
    st.markdown(result["answer"])
    calls = result.get("tool_calls", [])
    count = result.get("model_calls")
    st.caption(f"{MODES.get(result.get('mode'), '未知模式')} · "
               f"耗时 {result.get('elapsed_seconds', 0):.2f} 秒 · "
               f"模型调用 {count if count is not None else '未报告'} 次 · 工具记录 {len(calls)} 条")
    with st.expander(f"参考资料（{len(result.get('sources', []))}）"):
        if not result.get("sources"):
            st.caption("没有返回参考资料。")
        for i, source in enumerate(result.get("sources", []), 1):
            if not isinstance(source, dict):
                st.write(source)
                continue
            st.markdown(f"**资料 {i}**")
            st.text(str(source.get("source", "未提供文件名")))
            if source.get("page") is not None:
                st.caption(f"页码：{source['page']}")
            if source.get("chunk_id") is not None:
                st.caption(f"片段编号：{source['chunk_id']}")
            st.write(source.get("text", "未返回片段正文"))
    with st.expander(f"工具调用记录（{len(calls)}）"):
        if not calls:
            st.caption("该回答没有工具调用记录。")
        for i, call in enumerate(calls, 1):
            st.markdown(f"**步骤 {i}**")
            st.json(call)


with st.sidebar:
    st.header("运行设置")
    demo = st.toggle("演示模式（不调用 API）", value=True)
    mode = st.selectbox("回答方式", options=list(MODES), format_func=MODES.get)
    max_steps = st.slider("Agent 最大工具调用轮数", 1, 10, 5)
    if demo:
        st.warning("固定演示内容，仅用于检查页面与交互，不代表模型效果。")
    else:
        st.info("真实模式调用 A/B 接口，可能产生 API 费用；接口未实现时会明确报错。")
    st.caption("当前按单题处理。历史记录用于展示，不会作为上下文发送给模型。")
    if st.button("清空聊天记录"):
        st.session_state["chat_histories"] = {}
    st.divider()
    st.markdown("**功能范围**\n\n课程资料问答 · 数值计算 · 来源展示 · 工具调用记录")

st.title("课程学习助手")
st.caption("查找课程依据，核对计算过程，保留可复核的回答记录。")
chat_tab, report_tab = st.tabs(["学习问答", "评测结果"])

with chat_tab:
    if demo:
        st.info("当前为演示模式。可以输入任意问题，查看固定示例的来源与工具记录。")
    else:
        st.caption("真实回答依赖模型接口和资料索引。资料不足或调用失败时，请检查相应模块。")
    st.markdown("**提问示例：** RAG 的主要步骤是什么？｜计算 2 的 10 次方｜查出注意力公式后代入参数计算。")
    histories = st.session_state.setdefault("chat_histories", {})
    history = histories.setdefault(f"{demo}:{mode}", [])
    # 在选择模式时隔离历史，防止将演示内容混入真实聊天记录。
    for message in history:
        with st.chat_message(message["role"]):
            if message["role"] == "user":
                st.write(message["content"])
            elif message.get("error"):
                st.error(message["error"])
            else:
                show_result(message["result"])
    question = st.chat_input("输入你的课程问题", max_chars=4000)
    if question and question.strip():
        history.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.write(question)
        with st.chat_message("assistant"):
            with st.spinner("正在处理…"):
                try:
                    result = run_question(mode, question, demo=demo, max_steps=max_steps)
                except Exception as exc:
                    message = public_error(exc)
                    st.error(message)
                    history.append({"role": "assistant", "error": message})
                else:
                    show_result(result)
                    history.append({"role": "assistant", "result": result})
    if history:
        st.download_button("下载当前会话 JSON", json.dumps(
            {"demo": demo, "mode": mode, "messages": history}, ensure_ascii=False, indent=2),
            file_name=("demo-" if demo else "") + f"chat-{mode}.json", mime="application/json")

with report_tab:
    st.subheader("导入评测记录")
    st.caption("上传命令行评测生成的 run.json；会话 JSON 不是评测文件。网页只查看结果，不自动发起批量 API 调用。")
    upload = st.file_uploader("评测运行 JSON（最多 5 MB）", type=["json"])
    if upload is None:
        st.info("尚未导入结果。运行命令：python -m evaluation.evaluate run --demo")
    elif upload.size > 5 * 1024 * 1024:
        st.error("文件超过 5 MB，请导入较小的评测记录。")
    else:
        try:
            run = validate_run(json.loads(upload.getvalue().decode("utf-8-sig")))
            if not run.get("complete", False):
                st.warning("该运行未完整结束，当前结果仅覆盖已执行记录。")
            reviews = st.file_uploader("可选：人工复核 CSV", type=["csv"])
            if reviews is not None:
                run = apply_reviews(copy.deepcopy(run), reviews.getvalue().decode("utf-8-sig"))
                st.success("人工复核已应用到本次预览，请下载保存复核后的 JSON。")
            if run["demo"]:
                st.warning("这是演示运行，全部记录排除正式评分，不显示准确率或效果对比图。")
            else:
                rows = summarize(run)
                st.dataframe(rows, hide_index=True, width="stretch")
                st.caption("accuracy：全部评分完成后的总正确率；graded_accuracy：已评分子集正确率。"
                           "mean_success_seconds 只统计成功请求；执行错误按 0 分计入总正确率。")
                graded_rows = [r for r in rows if r["accuracy"] is not None]
                if graded_rows:
                    st.bar_chart([{"mode": r["mode"], "accuracy": r["accuracy"]} for r in graded_rows],
                                 x="mode", y="accuracy")
                else:
                    st.info("尚未完成全部人工复核，暂不展示总正确率图。")
                st.download_button("下载统计 CSV", "\ufeff" + csv_text(rows), "summary.csv", "text/csv")
            with st.expander("逐题记录与失败案例", expanded=False):
                st.json(run["records"])
            st.download_button("下载人工复核模板", "\ufeff" + review_template(run), "review_template.csv", "text/csv")
            st.download_button("下载当前评测 JSON", json.dumps(run, ensure_ascii=False, indent=2),
                               "reviewed-run.json", "application/json")
        except (ValueError, KeyError, TypeError, UnicodeError) as exc:
            st.error(f"无法读取评测文件：{exc}")

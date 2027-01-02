"""三人整合：课程学习助手的 Streamlit 应用入口。"""

import json
import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from evaluation.backends import MODES, public_error, run_question
from ui.components import render_message
from ui.materials import render_materials
from ui.reports import render_reports
from ui.state import current_conversation, new_conversation, select_conversation

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
configured = all(os.getenv(key, "").strip() for key in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"))
st.set_page_config(page_title="课程学习助手", page_icon=":material/menu_book:", layout="wide")
st.markdown("<style>" + (ROOT / "ui/styles.css").read_text(encoding="utf-8") + "</style>", unsafe_allow_html=True)
st.session_state.setdefault("mode_setting", "agent")
st.session_state.setdefault("demo_setting", not configured)
if not st.session_state.get("active_conversation"):
    new_conversation()

with st.sidebar:
    st.markdown('''<div class="course-brand"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="M12 5c-3-2-6-2-10-1v15c4-1 7-1 10 1 3-2 6-2 10-1V4c-4-1-7-1-10 1Z"/><path d="M12 5v15"/></svg>课程学习助手</div>''', unsafe_allow_html=True)
    st.button("新对话", icon=":material/add:", type="primary", width="stretch", key="new_chat", on_click=new_conversation)
    st.radio("页面", ["学习问答", "资料库", "实验评测"], key="page", label_visibility="collapsed")
    st.divider()
    st.caption("最近对话")
    conversations = list(st.session_state["conversations"].values())
    for conversation in reversed(conversations[-12:]):
        if conversation["messages"]:
            selected = conversation["id"] == st.session_state["active_conversation"]
            st.button(conversation["title"], key="conversation_" + conversation["id"],
                      type="primary" if selected else "tertiary", width="stretch", icon=":material/chat_bubble_outline:",
                      on_click=select_conversation, args=(conversation["id"],),
                      help=("当前对话 · " if selected else "") + ("演示" if conversation["demo"] else "真实") + " · " + MODES[conversation["mode"]])
    if not any(item["messages"] for item in conversations):
        st.caption("开始提问后，对话会出现在这里。")
    st.divider()
    with st.expander("设置", icon=":material/settings:", expanded=False):
        st.selectbox("回答模式", list(MODES), key="mode_setting", format_func=MODES.get, on_change=new_conversation)
        st.toggle("演示模式（不调用 API）", key="demo_setting", on_change=new_conversation)
        max_steps = st.slider("最多工具调用轮数", 1, 10, 5)
        st.caption("每轮可含多个工具，轮数受本地配置限制。")
        if not configured:
            st.caption("尚未配置模型，请在本地 .env 填写。")
        else:
            st.caption("模型配置已检测到。真实运行会调用 API。")
        st.caption("每题独立处理；对话保留在当前会话。")
    active = current_conversation()
    if active["messages"]:
        st.download_button("导出对话", json.dumps(active, ensure_ascii=False, indent=2),
                           "conversation.json", "application/json", width="stretch")

page = st.session_state["page"]
if page == "资料库":
    render_materials()
elif page == "实验评测":
    render_reports()
else:
    active = current_conversation()
    st.markdown('<div class="course-topbar">课程学习助手</div><div class="course-divider"></div>', unsafe_allow_html=True)
    if active["demo"]:
        st.caption("演示模式 · 固定示例，不会调用模型。切换真实模式需在本地配置 .env。")
    if not active["messages"]:
        st.markdown('<div class="welcome"><h1>今天想学点什么？</h1><p>查找课程依据，理解公式，核对计算过程。</p></div>', unsafe_allow_html=True)
        suggestions = ["解释 RAG 的主要步骤", "计算 1/sqrt(64)", "查找注意力公式，计算 d_k=64 时的缩放系数"]
        for column, suggestion in zip(st.columns(3), suggestions):
            if column.button(suggestion, width="stretch"):
                st.session_state["pending_question"] = suggestion
    for message in active["messages"]:
        render_message(message)
    pending = st.session_state.pop("pending_question", None)
    question = st.chat_input("向课程学习助手提问…", max_chars=4000) or pending
    if question and question.strip():
        message = {"role": "user", "content": question.strip()}
        active["messages"].append(message)
        if active["title"] == "新对话":
            active["title"] = question[:22] + ("…" if len(question) > 22 else "")
        render_message(message)
        with st.spinner("正在查找与思考…"):
            try:
                result = run_question(active["mode"], question, demo=active["demo"], max_steps=max_steps)
                message = {"role": "assistant", "result": result}
            except Exception as exc:
                message = {"role": "assistant", "error": public_error(exc)}
        active["messages"].append(message)
        st.rerun()
    st.caption("回答仅供学习参考，请核对资料来源。")

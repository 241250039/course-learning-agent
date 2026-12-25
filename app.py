"""成员 C：Streamlit 界面入口，目前仅提供项目状态展示。"""

import streamlit as st

st.set_page_config(page_title="课程学习辅助 Agent", page_icon="📚")
st.title("课程学习辅助 Agent")
st.info("项目框架已初始化；模型、资料检索和计算工具尚未接入。")
st.markdown("计划功能：课程资料问答、数值计算、多步工具调用和来源展示。")

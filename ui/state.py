import uuid
from datetime import datetime

import streamlit as st


def new_conversation():
    identifier = uuid.uuid4().hex
    conversation = {"id": identifier, "title": "新对话", "created_at": datetime.now().isoformat(),
                    "mode": st.session_state.get("mode_setting", "agent"),
                    "demo": st.session_state.get("demo_setting", True), "messages": []}
    st.session_state.setdefault("conversations", {})[identifier] = conversation
    st.session_state["active_conversation"] = identifier
    st.session_state["page"] = "学习问答"
    return conversation


def select_conversation(identifier):
    conversation = st.session_state["conversations"][identifier]
    st.session_state.update(active_conversation=identifier, mode_setting=conversation["mode"],
                            demo_setting=conversation["demo"], page="学习问答")


def current_conversation():
    return st.session_state["conversations"][st.session_state["active_conversation"]]

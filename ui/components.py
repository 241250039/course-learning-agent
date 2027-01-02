import streamlit as st

from evaluation.backends import MODES


def render_answer(result):
    if result.get("demo"):
        st.caption("演示记录 · 未调用模型")
    status = result.get("backend_status", "ok")
    if status != "ok":
        st.warning(f"本次任务未成功完成（{status}）")
    st.markdown(result["answer"])
    sources, calls = result.get("sources", []), result.get("tool_calls", [])
    count = result.get("model_calls")
    st.caption(f"{MODES.get(result.get('mode'), '未知模式')} · {result.get('elapsed_seconds', 0):.2f} 秒 · "
               f"模型调用 {count if count is not None else '未报告'} 次")
    if sources:
        with st.expander(f"参考资料 · {len(sources)}", icon=":material/menu_book:"):
            for source in sources:
                if not isinstance(source, dict):
                    st.write(source)
                    continue
                st.markdown("**" + str(source.get("source", "来源未提供")).replace("*", "") + "**")
                if source.get("page") is not None:
                    st.caption(f"第 {source['page']} 页")
                st.caption(str(source.get("chunk_id", "")))
                st.text(source.get("text", ""))
    if calls:
        with st.expander(f"工具调用 · {len(calls)}", icon=":material/build:"):
            for i, call in enumerate(calls, 1):
                if isinstance(call, dict):
                    label = call.get("name", "工具")
                    state = call.get("status", "未报告")
                    st.markdown(f"**{i}. {label}** · {state}")
                st.json(call)


def render_message(message):
    role = message["role"]
    avatar = ":material/person:" if role == "user" else ":material/menu_book:"
    with st.chat_message(role, avatar=avatar):
        if role == "user":
            st.markdown('<span class="user-message-marker"></span>', unsafe_allow_html=True)
            st.write(message["content"])
        elif message.get("error"):
            st.error(message["error"])
        else:
            render_answer(message["result"])

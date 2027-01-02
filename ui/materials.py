import os

import streamlit as st


def render_materials():
    st.header("资料库")
    st.caption("查看当前资料与检索结果。这里只调用本地检索，不消耗模型 API。")
    try:
        from src.retriever import build_index, load_documents, search_materials
        documents = load_documents()
        index = build_index()
        st.caption(f"{index.num_sources} 个文件 · {len(index.chunks)} 个片段 · "
                   f"目录：{os.getenv('COURSE_DATA_DIR') or 'data/samples'}")
        if not documents:
            st.info("当前资料目录没有可读取的文本。扫描 PDF 需要先转为可提取文字的文件。")
            return
        names = list(dict.fromkeys(document["source"] for document in documents))
        selected = st.selectbox("浏览文件", names)
        with st.expander("查看资料正文"):
            for doc in documents:
                if doc["source"] == selected:
                    if doc["page"] is not None:
                        st.caption(f"第 {doc['page']} 页")
                    st.text(doc["text"])
        with st.form("material_search"):
            query = st.text_input("试试检索", placeholder="例如：缩放点积注意力的系数")
            submitted = st.form_submit_button("检索资料", icon=":material/search:")
        if submitted and query.strip():
            hits = search_materials(query, top_k=3)
            if not hits:
                st.info("没有找到匹配资料，请调整关键词。")
            for hit in hits:
                with st.expander(hit["source"] + " · " + hit["chunk_id"], expanded=True):
                    st.caption(f"相关度 {hit['score']:.3f}")
                    st.text(hit["text"])
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        st.error(f"资料读取失败（{type(exc).__name__}）。请安装完整 requirements.txt 并检查 COURSE_DATA_DIR。")

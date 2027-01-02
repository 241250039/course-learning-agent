import copy
import json

import streamlit as st

from evaluation.core import apply_reviews, csv_text, review_template, summarize, validate_run


def render_reports():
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

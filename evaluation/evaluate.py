"""成员 C：python -m evaluation.evaluate --help。"""

import argparse
import hashlib
import json
import os
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from evaluation.backends import MODES, public_error, run_question
from evaluation.core import apply_reviews, csv_text, grade, review_template, summarize, validate_questions, validate_run

ROOT = Path(__file__).resolve().parents[1]


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def evaluate(questions, modes, *, demo=False, max_steps=5, runner=run_question, checkpoint=None):
    questions = validate_questions(questions)
    if not modes or len(modes) != len(set(modes)) or any(m not in MODES for m in modes):
        raise ValueError("实验模式无效或重复")
    run = {"schema_version": 1, "demo": demo, "created_at": datetime.now(timezone.utc).isoformat(),
           "dataset_sha256": hashlib.sha256(json.dumps(questions, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
           "settings": {"modes": modes, "max_steps": max_steps, "configured_model": os.getenv("LLM_MODEL", "unreported")},
           "planned_records": len(questions) * len(modes), "complete": False, "records": []}
    try:
        run["git_commit"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        run["git_commit"] = "unavailable"
    for q in questions:
        for mode in modes:
            row = {"id": q["id"], "category": q["category"], "question": q["question"],
                   "reference_answer": q["reference_answer"], "rubric": q["grading"].get("rubric", "数值容差评分"),
                   "expected_tools": q["expected_tools"], "mode": mode, "demo": demo}
            started = time.perf_counter()
            try:
                response = runner(mode, q["question"], demo=demo, max_steps=max_steps)
                row.update({key: response.get(key) for key in (
                    "answer", "sources", "tool_calls", "model_calls", "model")})
                backend_status = response.get("backend_status", "ok")
                row.update(status="ok" if backend_status == "ok" else "error",
                           backend_status=backend_status,
                           error=None if backend_status == "ok" else response.get("answer"))
            except Exception as exc:
                row.update(answer="", sources=[], tool_calls=[], status="error", error=public_error(exc),
                           model_calls=None, model=os.getenv("LLM_MODEL", "unreported"))
            row["elapsed_seconds"] = time.perf_counter() - started
            row["score"], row["grade_status"] = grade(q, row["answer"], demo=demo, status=row["status"])
            run["records"].append(row)
            if checkpoint:
                checkpoint(run)
    run["complete"] = True
    return validate_run(run)


def write_report(run, output):
    validate_run(run)
    output.mkdir(parents=True, exist_ok=True)
    dump(output / "run.json", run)
    rows = summarize(run)
    (output / "summary.csv").write_text(csv_text(rows), encoding="utf-8-sig")
    (output / "review_template.csv").write_text(review_template(run), encoding="utf-8-sig")
    lines = ["# 评测报告", "", f"运行时间：{run['created_at']}",
             f"题库 SHA256：`{run['dataset_sha256']}`", "",
             f"完成记录：{len(run['records'])}/{run.get('planned_records', '未知')}", ""]
    if not run.get("complete", False):
        lines += ["**此运行未完整结束，以下仅为已执行部分，不能当作完整题库结果。**", ""]
    if run["demo"]:
        lines += ["**演示运行：没有调用模型，所有记录排除正式评分。不能作为作业实验结论。**"]
    else:
        lines += ["未完成全部评分时不报告总正确率；已评分正确率仅反映已评分子集。", "",
                  "| 模式 | 总数 | 待复核 | 总正确率 | 成功请求平均耗时（秒） |", "|---|---:|---:|---:|---:|"]
        for r in rows:
            accuracy = f"{r['accuracy']:.1%}" if r["accuracy"] is not None else "待复核"
            latency = f"{r['mean_success_seconds']:.3f}" if r["mean_success_seconds"] is not None else "无成功请求"
            lines.append(f"| {MODES[r['mode']]} | {r['total']} | {r['pending']} | {accuracy} | {latency} |")
        models = {r.get("model", "unreported") for r in run["records"] if r["status"] == "ok"}
        if "unreported" in models or len(models) != 1:
            lines += ["", "注意：模型名称未完整报告或不一致，不能声称已完成同模型公平比较。"]
        lines += ["", "错误请求按 0 分计入准确率分母；耗时只统计成功请求，另见执行成功率。",
                  "组合任务完成率需人工同时检查回答、来源与必要工具执行情况。",
                  "模型调用次数缺失时保持未知，不能用工具调用数替代。", "",
                  "## 案例分析", "", "待人工选择真实成功和失败记录，说明错误原因及局限。"]
        if rows:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            fig, axes = plt.subplots(1, 2, figsize=(10, 4))
            complete = [r for r in rows if r["accuracy"] is not None]
            if complete:
                axes[0].bar([r["mode"] for r in complete], [r["accuracy"] for r in complete])
            else:
                axes[0].text(.5, .5, "Awaiting manual review", ha="center", va="center")
            axes[0].set(title="Accuracy (fully graded modes only)", ylim=(0, 1))
            timed = [r for r in rows if r["mean_success_seconds"] is not None]
            axes[1].bar([r["mode"] for r in timed], [r["mean_success_seconds"] for r in timed])
            axes[1].set(title="Mean latency of successful requests", ylabel="Seconds")
            fig.tight_layout()
            fig.savefig(output / "comparison.svg")
            plt.close(fig)
            lines += ["", "![对照图](comparison.svg)"]
    (output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="C 模块：三组对照评测和人工复核报告")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("run", help="执行题库；默认真实模式，不会自动回退演示")
    p.add_argument("--questions", type=Path, default=ROOT / "evaluation/questions.json")
    p.add_argument("--modes", nargs="+", choices=MODES, default=list(MODES))
    p.add_argument("--demo", action="store_true", help="只验证流程，不产生正式分数")
    p.add_argument("--max-steps", type=int, default=5)
    p.add_argument("--output", type=Path, default=ROOT / "results")
    p = sub.add_parser("report", help="读取运行结果，可导入人工复核 CSV")
    p.add_argument("run_file", type=Path)
    p.add_argument("--reviews", type=Path)
    p.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "run":
            if not 1 <= args.max_steps <= 20:
                raise ValueError("max-steps 必须介于 1 与 20")
            try:
                from dotenv import load_dotenv
                load_dotenv(ROOT / ".env")
            except ImportError:
                pass
            questions = validate_questions(json.loads(args.questions.read_text(encoding="utf-8-sig")))
            folder = args.output / (("demo-" if args.demo else "run-") + datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6])
            folder.mkdir(parents=True, exist_ok=False)
            run = evaluate(questions, args.modes, demo=args.demo, max_steps=args.max_steps,
                           checkpoint=lambda data: dump(folder / "run.json", data))
        else:
            run = validate_run(json.loads(args.run_file.read_text(encoding="utf-8-sig")))
            if args.reviews:
                apply_reviews(run, args.reviews.read_text(encoding="utf-8-sig"))
            folder = args.output
            if folder.resolve() == args.run_file.parent.resolve():
                raise ValueError("复核报告请选择新目录，保留原始运行记录")
            if folder.exists() and any(folder.iterdir()):
                raise ValueError("输出目录非空，请选择新目录")
        write_report(run, folder)
        print(f"报告已生成：{folder}")
        if run["demo"]:
            print("这是演示运行，不可作为正式实验结果。")
        elif any(row["status"] == "error" for row in run["records"]):
            print("存在执行错误，请查看 run.json；结果不代表已完成联调。")
            return 1
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())

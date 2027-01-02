"""独立于模型的题库校验、评分、人工复核和统计。"""

import csv
import io
import math
import re
import copy
from collections import defaultdict

NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
CATEGORIES = {"knowledge", "calculation", "combined"}


def validate_questions(questions):
    if not isinstance(questions, list) or not questions:
        raise ValueError("题库必须是非空 JSON 数组")
    # 保留 B 原题文件的字段结构，读取时转换为评测器的统一协议。
    questions = copy.deepcopy(questions)
    legacy_categories = {"资料问答": "knowledge", "计算题": "calculation", "组合题": "combined"}
    numeric_rules = {"B05": (0.1667, 0.00005), "B06": (3.32, 0.005), "B07": (0.375, 0.000001)}
    seen = set()
    for q in questions:
        if not isinstance(q, dict):
            raise ValueError("每道题必须是对象")
        if q.get("category") in legacy_categories:
            q["category"] = legacy_categories[q["category"]]
        if "grading" not in q and q.get("id") in {f"B{i:02}" for i in range(1, 11)}:
            if q["id"] in numeric_rules:
                expected, tolerance = numeric_rules[q["id"]]
                q["grading"] = {"type": "numeric", "expected": expected,
                                "abs_tol": tolerance, "rel_tol": 0}
            else:
                q["grading"] = {"type": "manual", "rubric":
                    "与参考答案要点一致，无明显事实错误；组合题另需实际资料出处及成功的检索、计算记录。全部满足记 1，否则记 0。"}
        for field in ("id", "question", "reference_answer", "source"):
            if not isinstance(q.get(field), str) or not q[field].strip():
                raise ValueError(f"缺少非空题目字段：{field}")
        if q["id"] in seen:
            raise ValueError(f"重复题目 ID：{q['id']}")
        seen.add(q["id"])
        if q.get("category") not in CATEGORIES:
            raise ValueError("无效题目 category")
        if not isinstance(q.get("expected_tools"), list) or any(
            t not in {"search_materials", "calculate"} for t in q["expected_tools"]
        ):
            raise ValueError("expected_tools 必须为约定工具名称的列表")
        rule = q.get("grading", {})
        if rule.get("type") not in {"manual", "numeric"}:
            raise ValueError("grading.type 必须为 manual 或 numeric")
        if rule["type"] == "manual" and not rule.get("rubric"):
            raise ValueError("人工评分题必须提供 rubric")
        if rule["type"] == "numeric":
            if "expected" not in rule:
                raise ValueError("数值评分缺少 expected")
            for field in ("expected", "abs_tol", "rel_tol"):
                v = rule.get(field, 0)
                if type(v) not in (int, float) or not math.isfinite(v) or (field != "expected" and v < 0):
                    raise ValueError("数值目标或误差容限不合法")
    return questions


def extract_number(answer):
    matches = re.findall(rf"^\s*最终数值\s*[:：]\s*({NUMBER})\s*$", answer, re.MULTILINE)
    if len(matches) == 1:
        return float(matches[0])
    if not matches and re.fullmatch(rf"\s*{NUMBER}\s*", answer):
        return float(answer.strip())
    return None


def grade(question, answer, *, demo=False, status="ok"):
    if demo:
        return None, "excluded_demo"
    if status != "ok":
        return 0, "execution_error"
    rule = question["grading"]
    if rule["type"] != "numeric" or question["category"] == "combined":
        return None, "pending_manual"
    value = extract_number(answer)
    if value is None or not math.isfinite(value):
        return None, "pending_manual"
    return int(math.isclose(value, rule["expected"], abs_tol=rule.get("abs_tol", 1e-6),
                            rel_tol=rule.get("rel_tol", 1e-6))), "auto_numeric"


def validate_run(run):
    if not isinstance(run, dict) or run.get("schema_version") != 1:
        raise ValueError("仅支持 schema_version=1 的评测 JSON")
    if type(run.get("demo")) is not bool or not isinstance(run.get("records"), list):
        raise ValueError("缺少合法的 demo 或 records")
    seen = set()
    for r in run["records"]:
        if not isinstance(r, dict) or r.get("mode") not in {"direct", "rag", "agent"} or not isinstance(r.get("id"), str):
            raise ValueError("记录的 id/mode 无效")
        key = (r["id"], r["mode"])
        if key in seen:
            raise ValueError("存在重复的题目/模式记录")
        seen.add(key)
        if type(r.get("demo")) is not bool or r["demo"] != run["demo"]:
            raise ValueError("演示标记不一致")
        if r.get("status") not in {"ok", "error"} or r.get("category") not in CATEGORIES:
            raise ValueError("记录状态或类别无效")
        score = r.get("score")
        if score is not None and (type(score) not in (int, float) or score not in (0, 1)):
            raise ValueError("score 只能为 0、1 或 null")
        elapsed = r.get("elapsed_seconds")
        if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0:
            raise ValueError("耗时必须为有限非负数")
        calls = r.get("model_calls")
        if calls is not None and (type(calls) is not int or calls < 0):
            raise ValueError("model_calls 不合法")
        if r["status"] == "error" and score != 0 and not r["demo"]:
            raise ValueError("真实执行失败记录必须计 0 分")
    return run


def apply_reviews(run, text):
    validate_run(run)
    if run["demo"]:
        raise ValueError("演示记录不能进行正式评分")
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    if not {"id", "mode", "score", "reviewer", "comment"}.issubset(reader.fieldnames or []):
        raise ValueError("复核 CSV 缺少 id/mode/score/reviewer/comment 列")
    rows = list(reader)
    lookup = {(r["id"], r["mode"]): r for r in run["records"]}
    seen, updates = set(), []
    for row in rows:
        if not row.get("score", "").strip():
            continue
        key = (row.get("id"), row.get("mode"))
        if key not in lookup or key in seen:
            raise ValueError("复核表含未知或重复 id/mode")
        seen.add(key)
        if row["score"].strip() not in {"0", "1"}:
            raise ValueError("人工评分只能填写 0 或 1")
        if not row.get("reviewer", "").strip() or not row.get("comment", "").strip():
            raise ValueError("评分时必须填写 reviewer 和 comment")
        if lookup[key]["status"] != "ok":
            raise ValueError("不能改写执行失败记录的分数")
        updates.append((lookup[key], row))
    for target, row in updates:
        target.update(score=int(row["score"]), grade_status="manual_reviewed",
                      reviewer=row["reviewer"].strip(), review_comment=row["comment"].strip())
    return run


def summarize(run):
    validate_run(run)
    groups = defaultdict(list)
    for r in run["records"]:
        if not r["demo"]:
            groups[r["mode"]].append(r)
    result = []
    for mode, records in groups.items():
        n = len(records)
        graded = [r for r in records if r.get("score") is not None]
        correct = sum(r["score"] for r in graded)
        successful = [r for r in records if r["status"] == "ok"]
        combined = [r for r in records if r["category"] == "combined"]
        counts = [r["model_calls"] for r in successful if r.get("model_calls") is not None]
        result.append({"mode": mode, "total": n, "graded": len(graded), "pending": n-len(graded),
            "correct": correct, "accuracy": correct/n if len(graded) == n else None,
            "graded_accuracy": correct/len(graded) if graded else None,
            "execution_success_rate": len(successful)/n,
            "combined_completion_rate": (sum(r["score"] for r in combined)/len(combined)
                if combined and all(r.get("score") is not None for r in combined) else None),
            "mean_success_seconds": sum(r["elapsed_seconds"] for r in successful)/len(successful) if successful else None,
            "mean_model_calls": sum(counts)/len(counts) if counts else None,
            "model_calls_coverage": f"{len(counts)}/{len(successful)}",
            "models": ", ".join(sorted({str(r.get("model", "unreported")) for r in records}))})
    return result


def csv_text(rows, fields=None):
    buffer = io.StringIO(newline="")
    fields = fields if fields is not None else (list(rows[0]) if rows else ["mode", "total", "accuracy"])
    writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        safe = {k: ("'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v)
                for k, v in row.items()}
        writer.writerow(safe)
    return buffer.getvalue()


def review_template(run):
    return csv_text([{**r, "score": "", "reviewer": "", "comment": ""} for r in run["records"]],
                    ["id", "mode", "question", "answer", "reference_answer", "rubric", "grade_status",
                     "score", "reviewer", "comment"])

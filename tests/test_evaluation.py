import copy
import json
from pathlib import Path

import pytest

from evaluation.backends import normalize_result, run_question
from evaluation.core import apply_reviews, grade, summarize, validate_questions, validate_run
from evaluation.evaluate import evaluate, write_report

ROOT = Path(__file__).resolve().parents[1]


def sample_question(category="calculation"):
    return {"id": "test-1", "category": category, "question": "测试题：3+4？",
            "reference_answer": "7", "source": "测试构造", "expected_tools": ["calculate"],
            "grading": {"type": "numeric", "expected": 7, "abs_tol": 1e-6, "rel_tol": 0}}


def fake_runner(mode, question, **kwargs):
    return {"answer": "计算过程略。\n最终数值：7", "sources": [], "tool_calls": [],
            "model_calls": 1, "model": "test-only"}


def test_c_question_set_has_ten_valid_items():
    questions = validate_questions(json.loads((ROOT / "evaluation/questions.json").read_text(encoding="utf-8")))
    c_questions = [q for q in questions if q["id"].startswith("C")]
    assert len(c_questions) == 10
    assert all(q["owner"] == "C" for q in c_questions)
    from collections import Counter
    assert len(questions) == 30
    assert Counter(q["category"] for q in questions) == {"knowledge": 10, "calculation": 10, "combined": 10}


def test_duplicate_question_ids_are_rejected():
    with pytest.raises(ValueError):
        validate_questions([sample_question(), sample_question()])


@pytest.mark.parametrize("expected", [float("nan"), float("inf"), "7", True])
def test_invalid_numeric_rules_rejected(expected):
    q = sample_question()
    q["grading"]["expected"] = expected
    with pytest.raises(ValueError):
        validate_questions([q])


@pytest.mark.parametrize("answer,score", [("最终数值：7", 1), ("7", 1), ("最终数值：8", 0),
    ("中间结果是7，但结论不确定", None), ("最终数值：7\n最终数值：8", None)])
def test_numeric_scoring_avoids_extracting_intermediate_numbers(answer, score):
    assert grade(sample_question(), answer)[0] == score


def test_combined_tasks_require_review_even_if_number_is_right():
    assert grade(sample_question("combined"), "7") == (None, "pending_manual")


def test_demo_excluded_from_all_metrics_and_review():
    run = evaluate([sample_question()], ["agent"], demo=True)
    assert run["records"][0]["score"] is None
    assert summarize(run) == []
    with pytest.raises(ValueError):
        apply_reviews(run, "id,mode,score,reviewer,comment\ntest-1,agent,1,C,ok\n")


def test_errors_are_zero_and_in_accuracy_denominator():
    def broken(*args, **kwargs):
        raise RuntimeError("secret-key-should-not-be-logged")
    run = evaluate([sample_question()], ["agent"], runner=broken)
    summary = summarize(run)[0]
    assert summary["accuracy"] == 0
    assert summary["execution_success_rate"] == 0
    assert summary["mean_success_seconds"] is None
    assert "secret-key" not in json.dumps(run)


def test_pending_review_does_not_get_presented_as_overall_accuracy():
    run = evaluate([sample_question("combined")], ["agent"], runner=fake_runner)
    assert summarize(run)[0]["accuracy"] is None
    apply_reviews(run, "id,mode,score,reviewer,comment\ntest-1,agent,1,C,已核验来源和工具记录\n")
    assert summarize(run)[0]["combined_completion_rate"] == 1


def test_invalid_reviews_are_atomic():
    run = evaluate([sample_question("combined")], ["agent", "direct"], runner=fake_runner)
    before = copy.deepcopy(run)
    with pytest.raises(ValueError):
        apply_reviews(run, "id,mode,score,reviewer,comment\ntest-1,agent,1,C,ok\nunknown,direct,1,C,ok\n")
    assert run == before


def test_mixed_demo_markers_rejected():
    run = evaluate([sample_question()], ["direct"], runner=fake_runner)
    run["records"][0]["demo"] = True
    with pytest.raises(ValueError):
        validate_run(run)


def test_actual_ab_adapters_receive_questions_not_reference_answers(monkeypatch):
    seen = []
    def call_model(messages, tools=None):
        seen.extend(messages)
        return {"content": "最终数值：7", "model": "test-only"}
    monkeypatch.setattr("src.llm_client.call_model", call_model)
    monkeypatch.setattr("src.retriever.search_materials", lambda query, top_k=3: [
        {"text": "测试资料", "source": "test", "page": None, "chunk_id": "t1", "score": .5}])
    result = run_question("rag", "测试查询")
    assert result["model_calls"] == 1 and len(result["sources"]) == 1
    assert seen[-1]["content"] == "测试查询"
    assert "reference_answer" not in json.dumps(seen)


def test_real_unimplemented_agent_raises_without_demo_fallback(monkeypatch):
    def missing(*args, **kwargs):
        raise NotImplementedError("stub")
    monkeypatch.setattr("src.agent.run_agent", missing)
    with pytest.raises(NotImplementedError):
        run_question("agent", "test")


def test_normalizer_preserves_unknown_call_count():
    assert normalize_result("hello")["model_calls"] is None
    with pytest.raises(ValueError):
        normalize_result({"answer": ""})


def test_report_outputs_and_real_chart(tmp_path):
    run = evaluate([sample_question()], ["direct", "rag", "agent"], runner=fake_runner)
    write_report(run, tmp_path)
    for name in ["run.json", "summary.csv", "review_template.csv", "report.md", "comparison.svg"]:
        assert (tmp_path / name).is_file()


def test_demo_report_does_not_create_performance_chart(tmp_path):
    run = evaluate([sample_question()], ["agent"], demo=True)
    write_report(run, tmp_path)
    assert not (tmp_path / "comparison.svg").exists()

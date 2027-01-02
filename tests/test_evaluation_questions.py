"""B 准备的评测题结构检查。"""

import json
import unittest
from pathlib import Path

from src.retriever import build_index
from src.tools import calculate

PROJECT_ROOT = Path(__file__).resolve().parent.parent
QUESTIONS_FILE = PROJECT_ROOT / "evaluation" / "questions.json"
SAMPLES_DIR = PROJECT_ROOT / "data" / "samples"


class BQuestionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
        cls.b_questions = [question for question in cls.questions if question["id"].startswith("B")]

    def test_b_has_ten_unique_questions(self):
        ids = [question["id"] for question in self.b_questions]
        self.assertEqual(len(self.b_questions), 10)
        self.assertEqual(len(set(ids)), 10)

    def test_required_fields_and_types(self):
        required = {
            "id",
            "category",
            "question",
            "reference_answer",
            "source",
            "expected_tools",
        }
        allowed_tools = {"search_materials", "calculate"}
        allowed_categories = {"资料问答", "计算题", "组合题"}

        for question in self.b_questions:
            self.assertEqual(set(question), required, question["id"])
            for field in ("id", "category", "question", "reference_answer", "source"):
                self.assertIsInstance(question[field], str)
                self.assertTrue(question[field].strip(), (question["id"], field))
            self.assertIsInstance(question["expected_tools"], list)
            self.assertTrue(set(question["expected_tools"]) <= allowed_tools)
            self.assertIn(question["category"], allowed_categories)

    def test_each_source_exists_in_public_samples(self):
        for question in self.b_questions:
            self.assertTrue(
                (SAMPLES_DIR / question["source"]).is_file(),
                (question["id"], question["source"]),
            )

    def test_expected_tools_match_question_category(self):
        for question in self.b_questions:
            if question["category"] == "资料问答":
                self.assertEqual(question["expected_tools"], ["search_materials"])
            elif question["category"] == "计算题":
                self.assertEqual(question["expected_tools"], ["calculate"])
            else:
                self.assertEqual(
                    question["expected_tools"], ["search_materials", "calculate"]
                )

    def test_expected_source_is_retrieved_in_top_three(self):
        index = build_index(SAMPLES_DIR)
        for question in self.b_questions:
            hits = index.search(question["question"], top_k=3)
            self.assertIn(
                question["source"],
                {hit["source"] for hit in hits},
                question["id"],
            )

    def test_calculation_references_match_tool_results(self):
        cases = {
            "B05": ("1/sqrt(36)", 4),
            "B06": ("exp(1.2)", 2),
            "B07": ("3/8", 3),
            "B08": ("1/sqrt(256)", 4),
            "B09": ("exp(0.8)", 2),
            "B10": ("exp(2/2)/(exp(2/2)+exp(0/2))", 4),
        }
        by_id = {question["id"]: question for question in self.b_questions}
        for question_id, (expression, digits) in cases.items():
            result = calculate(expression)
            self.assertTrue(result["ok"], (question_id, result))
            expected = f"{result['value']:.{digits}f}"
            self.assertIn(expected, by_id[question_id]["reference_answer"])


if __name__ == "__main__":
    unittest.main()

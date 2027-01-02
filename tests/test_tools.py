"""计算工具的安全性、正确性和错误处理测试。"""

import tempfile
import unittest
from pathlib import Path

from src.tools import calculate


class CalculatorTests(unittest.TestCase):
    def assert_ok(self, expression, expected, places=7):
        result = calculate(expression)
        self.assertTrue(result["ok"], result)
        self.assertIsNone(result["error"])
        if isinstance(expected, int) and not isinstance(expected, bool):
            self.assertEqual(result["value"], expected)
        else:
            self.assertAlmostEqual(result["value"], expected, places=places)

    def assert_error(self, expression, message_fragment=None):
        result = calculate(expression)
        self.assertEqual(set(result), {"ok", "value", "error"})
        self.assertFalse(result["ok"])
        self.assertIsNone(result["value"])
        self.assertIsInstance(result["error"], str)
        if message_fragment:
            self.assertIn(message_fragment, result["error"])

    def test_arithmetic_and_precedence(self):
        self.assert_ok("1 + 2 * 3", 7)
        self.assert_ok("(1 + 2) * 3", 9)
        self.assert_ok("2^10", 1024)
        self.assert_ok("7 // 2", 3)
        self.assert_ok("7 % 4", 3)
        self.assert_ok("-3 + 5", 2)

    def test_math_functions_and_constants(self):
        self.assert_ok("sqrt(64)", 8.0)
        self.assert_ok("1/sqrt(64)", 0.125)
        self.assert_ok("exp(1.5)", 4.4816890703380645)
        self.assert_ok("log(8, 2)", 3.0)
        self.assert_ok("ln(e)", 1.0)
        self.assert_ok("sin(pi/2)", 1.0)
        self.assert_ok("round(2.345, 2)", 2.35)
        self.assert_ok("min(3, 5) + max(3, 5)", 8)

    def test_unicode_math_input(self):
        self.assert_ok("（1＋2）×3", 9)
        self.assert_ok("10÷2−π", 5 - 3.141592653589793)

    def test_invalid_inputs_return_error_dict(self):
        self.assert_error("", "不能为空")
        self.assert_error("   ", "不能为空")
        self.assert_error(None, "必须是字符串")
        self.assert_error("1 + * 2", "语法错误")
        self.assert_error("x + 1", "不允许使用变量")
        self.assert_error("foo(1)", "不支持的函数")

    def test_arithmetic_errors_are_explained(self):
        self.assert_error("1/0", "除数")
        self.assert_error("0**-1", "除数")
        self.assert_error("sqrt(-1)", "定义域")
        self.assert_error("(-1)**0.5", "实数")
        self.assert_error("2**1001", "指数")
        self.assert_error("1e309", "溢出")
        self.assert_error("min()", "参数")

    def test_expression_limits(self):
        self.assert_error("1" * 501, "过长")
        self.assert_error("1+" * 80 + "1", "复杂")

    def test_arbitrary_code_is_not_executed(self):
        result = calculate("__import__('os').system('echo hacked')")
        self.assertFalse(result["ok"])
        self.assertIsNone(result["value"])

        with tempfile.TemporaryDirectory() as temporary:
            marker = Path(temporary) / "should_not_exist.txt"
            expression = f"__import__('pathlib').Path({str(marker)!r}).write_text('x')"
            result = calculate(expression)
            self.assertFalse(result["ok"])
            self.assertFalse(marker.exists())

    def test_attribute_access_is_rejected(self):
        self.assert_error("(1).real", "不支持")
        self.assert_error("[1, 2][0]", "不支持")


if __name__ == "__main__":
    unittest.main()

"""成员 B：白名单数学计算工具。

表达式通过 Python ``ast`` 解析后递归求值，不使用 ``eval``。只允许数字、
四则与幂运算、括号、数学常量和白名单函数，不能访问属性、导入模块或执行
任意代码。这样即使模型生成了意料之外的表达式，也只会得到一条明确的错误
信息，而不会运行任意程序。
"""

from __future__ import annotations

import ast
import math
import operator
from typing import Callable, NoReturn

MAX_EXPRESSION_LENGTH = 500
MAX_AST_NODES = 100
MAX_ABS_EXPONENT = 1000
MAX_INTEGER_BITS = 16384

_CONSTANTS = {"pi": math.pi, "e": math.e, "tau": math.tau}

_FUNCTIONS: dict[str, Callable[..., int | float]] = {
    "sqrt": math.sqrt,
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "floor": math.floor,
    "ceil": math.ceil,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "exp": math.exp,
    "log": math.log,
    "ln": math.log,
    "log10": math.log10,
    "log2": math.log2,
}

_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPERATORS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

# 常见数学写法：支持 ×、÷、全角数字/括号，并把 ^ 当作乘方。
_TRANSLATION = str.maketrans(
    {
        "×": "*",
        "·": "*",
        "÷": "/",
        "−": "-",
        "–": "-",
        "＋": "+",
        "－": "-",
        "＊": "*",
        "／": "/",
        "（": "(",
        "）": ")",
        "，": ",",
        "π": "pi",
        "^": "**",
        **{chr(0xFF10 + digit): str(digit) for digit in range(10)},
    }
)


class _CalculationError(Exception):
    """可以安全返回给调用者的表达式错误。"""


def _error(message: str) -> dict:
    return {"ok": False, "value": None, "error": message}


def _fail(message: str) -> NoReturn:
    raise _CalculationError(message)


def _is_real_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_real(value: object) -> int | float:
    if isinstance(value, complex):
        _fail("计算结果必须是实数")
    if not _is_real_number(value):
        _fail("表达式的结果必须是数值")
    if isinstance(value, float) and not math.isfinite(value):
        _fail("数值溢出，请缩小计算规模")
    if isinstance(value, int) and value.bit_length() > MAX_INTEGER_BITS:
        _fail("整数结果过大，请缩小计算规模")
    return value


def _evaluate(node: ast.AST) -> int | float:
    if isinstance(node, ast.Constant):
        if not _is_real_number(node.value):
            _fail("只支持整数和浮点数常量")
        if isinstance(node.value, float) and not math.isfinite(node.value):
            _fail("数值溢出，请缩小计算规模")
        return node.value

    if isinstance(node, ast.Name):
        if node.id in _CONSTANTS:
            return _CONSTANTS[node.id]
        _fail(f"不允许使用变量：{node.id}")

    if isinstance(node, ast.UnaryOp):
        if type(node.op) not in _UNARY_OPERATORS:
            _fail("不支持的一元运算符")
        operand = _evaluate(node.operand)
        return _check_real(_UNARY_OPERATORS[type(node.op)](operand))

    if isinstance(node, ast.BinOp):
        operation = _BINARY_OPERATORS.get(type(node.op))
        if operation is None:
            _fail("不支持的二元运算符")
        left = _evaluate(node.left)
        right = _evaluate(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > MAX_ABS_EXPONENT:
            _fail(f"指数的绝对值不能超过 {MAX_ABS_EXPONENT}")
        if (isinstance(node.op, ast.Pow) and isinstance(left, int) and isinstance(right, int)
                and right > 0 and abs(left) > 1 and left.bit_length() * right > MAX_INTEGER_BITS):
            _fail("整数结果过大，请缩小计算规模")
        return _check_real(operation(left, right))

    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name):
            _fail("只允许直接调用白名单函数")
        if node.keywords:
            _fail("函数调用不支持关键字参数")
        if any(isinstance(argument, ast.Starred) for argument in node.args):
            _fail("函数调用不支持星号展开")
        function = _FUNCTIONS.get(node.func.id)
        if function is None:
            _fail(f"不支持的函数：{node.func.id}")
        arguments = [_evaluate(argument) for argument in node.args]
        return _check_real(function(*arguments))

    _fail("表达式中包含不支持的语法")


def _normalize(expression: str) -> str:
    return expression.translate(_TRANSLATION).strip()


def calculate(expression: str) -> dict:
    """安全地计算数学表达式，返回 ``ok``、``value``、``error`` 字段。

    示例：``calculate("1 / sqrt(64)")``、``calculate("exp(1.5)")``。
    错误时 ``value`` 为 ``None``，``error`` 给出可读原因。
    """
    if not isinstance(expression, str):
        return _error("表达式必须是字符串")
    normalized = _normalize(expression)
    if not normalized:
        return _error("表达式不能为空")
    if len(normalized) > MAX_EXPRESSION_LENGTH:
        return _error(f"表达式过长，最多允许 {MAX_EXPRESSION_LENGTH} 个字符")

    try:
        tree = ast.parse(normalized, mode="eval")
    except SyntaxError:
        return _error("表达式语法错误，请检查括号和运算符")
    except RecursionError:
        return _error("表达式嵌套过深")
    except (ValueError, MemoryError):
        return _error("表达式无法解析，请简化后重试")

    if sum(1 for _ in ast.walk(tree)) > MAX_AST_NODES:
        return _error("表达式过于复杂")

    try:
        value = _evaluate(tree.body)
        return {"ok": True, "value": value, "error": None}
    except _CalculationError as exc:
        return _error(str(exc))
    except ZeroDivisionError:
        return _error("除数不能为 0")
    except OverflowError:
        return _error("数值溢出，请缩小计算规模")
    except ValueError:
        return _error("数学函数参数超出定义域")
    except TypeError:
        return _error("函数参数的数量或类型不正确")
    except MemoryError:
        return _error("表达式过于复杂，无法计算")
    except Exception:
        # 不向调用者或模型泄露内部异常细节；正常输入不应走到这里。
        return _error("无法计算该表达式，请检查输入")


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2:
        print("用法：python -m src.tools \"1/sqrt(64)\"")
        raise SystemExit(2)
    print(calculate(sys.argv[1]))

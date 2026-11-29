"""Calculator and Unit Conversion tool for KAZ AI."""
from __future__ import annotations
import ast
import math
import operator
from pydantic import BaseModel

class CalculateArgs(BaseModel):
    expression: str

# Safe operators for AST math evaluation
SAFE_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

SAFE_FUNCTIONS = {
    "sqrt": math.sqrt,
    "abs": abs,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "exp": math.exp,
    "pi": math.pi,
    "e": math.e,
}

def _eval_node(node: ast.AST) -> float | int:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    elif isinstance(node, ast.BinOp):
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        op_type = type(node.op)
        if op_type in SAFE_OPERATORS:
            return SAFE_OPERATORS[op_type](left, right)
    elif isinstance(node, ast.UnaryOp):
        operand = _eval_node(node.operand)
        op_type = type(node.op)
        if op_type in SAFE_OPERATORS:
            return SAFE_OPERATORS[op_type](operand)
    elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        func_name = node.func.id.lower()
        if func_name in SAFE_FUNCTIONS:
            args = [_eval_node(arg) for arg in node.args]
            return SAFE_FUNCTIONS[func_name](*args)
    elif isinstance(node, ast.Name):
        name = node.id.lower()
        if name in SAFE_FUNCTIONS:
            return SAFE_FUNCTIONS[name]
    raise ValueError("Unsupported or unsafe expression.")

async def calculate_tool(args: CalculateArgs) -> tuple[bool, str]:
    """Evaluates mathematical expressions, unit conversions, and calculations safely."""
    expr = args.expression.strip()
    if not expr:
        return False, "Empty calculation expression."

    # Handle quick unit / temperature conversion patterns
    expr_clean = expr.lower().replace("^", "**")

    # Celsius to Fahrenheit conversion e.g. "25 c to f"
    import re
    c_to_f_match = re.match(r"^(-?\d+(?:\.\d+)?)\s*(?:c|celsius)\s+(?:to|in)\s*(?:f|fahrenheit)$", expr_clean)
    if c_to_f_match:
        c = float(c_to_f_match.group(1))
        f = (c * 9 / 5) + 32
        return True, f"{c}°C = {f:.2f}°F"

    # Fahrenheit to Celsius conversion e.g. "77 f to c"
    f_to_c_match = re.match(r"^(-?\d+(?:\.\d+)?)\s*(?:f|fahrenheit)\s+(?:to|in)\s*(?:c|celsius)$", expr_clean)
    if f_to_c_match:
        f = float(f_to_c_match.group(1))
        c = (f - 32) * 5 / 9
        return True, f"{f}°F = {c:.2f}°C"

    try:
        parsed = ast.parse(expr_clean, mode="eval")
        result = _eval_node(parsed.body)
        if isinstance(result, float) and result.is_integer():
            result = int(result)
        return True, f"{expr} = {result}"
    except Exception as e:
        return False, f"Could not calculate '{expr}': {e}"

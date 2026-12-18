import ast
import operator
from datetime import datetime, timezone
from typing import Any, Callable


def get_time(**_: Any) -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


_OPS = {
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


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 1000:
            raise ValueError("exponent too large")
        return _OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("unsupported expression")


def calculator(expression: str = "", **_: Any) -> str:
    if len(expression) > 200:
        raise ValueError("expression too long")
    result = _eval(ast.parse(expression.replace("^", "**"), mode="eval"))
    return str(int(result)) if isinstance(result, float) and result.is_integer() else str(result)


BUILTIN_TOOLS: dict[str, dict[str, Any]] = {
    "get_time": {
        "handler": get_time,
        "definition": {
            "type": "function",
            "function": {
                "name": "get_time",
                "description": "Get the current UTC date and time in ISO 8601 format.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
    },
    "calculator": {
        "handler": calculator,
        "definition": {
            "type": "function",
            "function": {
                "name": "calculator",
                "description": "Evaluate an arithmetic expression, e.g. '2 + 3 * (4 - 1)'.",
                "parameters": {
                    "type": "object",
                    "properties": {"expression": {"type": "string", "description": "Arithmetic expression"}},
                    "required": ["expression"],
                },
            },
        },
    },
}


def tool_name(tool: dict[str, Any]) -> str:
    return tool.get("function", tool).get("name", "")


def resolve_tools(pipe_tools: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Callable]]:
    defs: list[dict[str, Any]] = []
    handlers: dict[str, Callable] = {}
    for t in pipe_tools:
        name = tool_name(t)
        if not name:
            continue
        if name in BUILTIN_TOOLS:
            defs.append(BUILTIN_TOOLS[name]["definition"])
            handlers[name] = BUILTIN_TOOLS[name]["handler"]
        else:
            defs.append(t)
    return defs, handlers


def execute_tool(handlers: dict[str, Callable], name: str, arguments: dict[str, Any]) -> str:
    handler = handlers.get(name)
    if handler is None:
        return f"error: tool '{name}' is not executable on the server"
    try:
        return str(handler(**(arguments or {})))
    except Exception as e:
        return f"error: {e}"

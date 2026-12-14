"""A bounded Python literal reader for static documentation and settings."""

import ast
import math


MAX_LITERAL_BYTES = 4096
MAX_LITERAL_NODES = 256
MAX_DEPTH = 12


def literal(text):
    """Return a recursively typed JSON value, or None for an unsupported expression."""
    if len(text.encode()) > MAX_LITERAL_BYTES:
        return None
    try:
        node = ast.parse(text, mode="eval").body
    except (SyntaxError, ValueError, RecursionError, OverflowError):
        return None
    return literal_node(node, text)


def literal_node(node, source):
    if len(source.encode()) > MAX_LITERAL_BYTES or sum(1 for _ in ast.walk(node)) > MAX_LITERAL_NODES:
        return None
    try:
        return read_node(node)
    except ValueError:
        return None


def read_node(node, depth=0):
    if depth > MAX_DEPTH:
        raise ValueError("literal too deep")
    if isinstance(node, ast.Constant):
        return scalar(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        if isinstance(node.operand, ast.Constant) and type(node.operand.value) in (int, float):
            value = node.operand.value
            return scalar(-value if isinstance(node.op, ast.USub) else value)
    if isinstance(node, (ast.List, ast.Tuple)):
        return {"type": "list" if isinstance(node, ast.List) else "tuple",
                "value": [read_node(item, depth + 1) for item in node.elts]}
    if isinstance(node, ast.Dict):
        value = {}
        for key, child in zip(node.keys, node.values, strict=True):
            if not isinstance(key, ast.Constant) or type(key.value) is not str or key.value in value:
                raise ValueError("unsupported or duplicate dict key")
            value[key.value] = read_node(child, depth + 1)
        return {"type": "dict", "value": value}
    raise ValueError("nonliteral expression")


def scalar(value):
    kind = type(value)
    if kind is float and not math.isfinite(value):
        raise ValueError("non-finite float")
    if kind not in (type(None), bool, int, float, str):
        raise ValueError("unsupported literal type")
    if kind is int and value.bit_length() > 512:
        raise ValueError("integer too large")
    return {"type": "none" if value is None else kind.__name__, "value": value}

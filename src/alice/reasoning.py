"""Small, deterministic hints for arithmetic and ambiguous references."""

import ast
from decimal import Decimal, Inexact, localcontext
from fractions import Fraction
import operator
import re


def arithmetic_check(text):
    """Evaluate a bounded standalone arithmetic expression without executing user code."""
    text = re.sub(r"^\s*(?:(?:new|unrelated|different|quick) (?:question|topic|subject)|"
                  r"switching gears)\s*[.:,!?]\s*", "", text, count=1, flags=re.I)
    match = re.fullmatch(
        r"(?:(?:calculate|compute|evaluate|what is|what's|solve)\s+)?"
        r"([0-9().+*/\u00d7\u00f7 -]{3,96})[?=]?", text.strip(), re.I)
    if not match or re.fullmatch(r"\d+-\d+-\d+", match[1]):
        return ""
    expression = match[1].strip().replace("\u00d7", "*").replace("\u00f7", "/")
    operations = {ast.Add: operator.add, ast.Sub: operator.sub,
                  ast.Mult: operator.mul, ast.Div: operator.truediv}

    def value(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return Fraction(ast.get_source_segment(expression, node))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -value(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in operations:
            return operations[type(node.op)](value(node.left), value(node.right))
        raise ValueError("Unsupported operation")

    try:
        root = ast.parse(expression, mode="eval").body
        if isinstance(root, ast.BinOp) and len(list(ast.walk(root))) <= 48:
            result = value(root)
            hint = f"Exact arithmetic check: {expression} = {result}."
            if result.denominator != 1:
                # Only offer a decimal if it is exact within the display budget.
                with localcontext() as ctx:
                    ctx.prec = 24
                    decimal = Decimal(result.numerator) / result.denominator
                    if not ctx.flags[Inexact]:
                        hint += f" Give the exact decimal result {decimal:f}."
            return hint
    except (SyntaxError, ValueError, ZeroDivisionError):
        return ""
    return ""


def ambiguous_pair(history, text):
    """Restrict the check to a question about the reported clause itself."""
    premise = next((t.strip() for role, t in reversed(history) if role == "user"), "")
    inline = re.fullmatch(r"([^.!?]+)[.!]\s+((?:who|which person|whom)\b.+)", text.strip(), re.I)
    if inline:
        premise, text = inline.groups()
    if re.search(r"\b(?:who|which person|whom)\b", text, re.I):
        names = re.fullmatch(
            r"([A-Z][a-z]+) (?:told|informed|warned|reminded|notified|assured) "
            r"([A-Z][a-z]+) (?:that )?(he|she|they) ([^.!?]+)[.!]?", premise)
        if names and names[1] != names[2]:
            def predicate(line):
                return re.sub(r"^(?:was|were|is|are|has|have|had)\s+", "", line.strip().casefold())
            question = re.fullmatch(r"(?:who|which person)\s+([^?!.]+)[?!.]?", text.strip(), re.I)
            if question and predicate(question[1]) == predicate(names[4]):
                return names[1], names[2]
    return None


def acknowledges_ambiguity(pair, answer):
    if not pair:
        return True
    line = answer.casefold().replace("’", "'")
    if not all(re.search(rf"\b{re.escape(name.casefold())}\b", line) for name in pair):
        return False
    return bool(re.search(
        r"\b(?:ambiguous|unclear|either|could be|could have|might|can't tell|cannot tell|"
        r"can't determine|not enough|don't know|don't have enough|unsure|uncertain|"
        r"doesn't (?:say|specify)|impossible to (?:tell|know)|no way to (?:tell|know))\b", line))

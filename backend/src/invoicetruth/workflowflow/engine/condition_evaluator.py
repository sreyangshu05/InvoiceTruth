"""WorkflowFlow Condition Evaluator - Deterministic expression evaluation."""

from __future__ import annotations

from typing import Any


class ConditionEvaluator:
    """Deterministic condition expression evaluator.

    Evaluates JSON-based expression trees against a context.
    Supports logical operators (AND, OR, NOT) and comparison operators.
    No user code execution - purely declarative.
    """

    # Supported comparison operators
    COMPARISON_OPERATORS = {
        "=",
        "!=",
        ">",
        ">=",
        "<",
        "<=",
        "in",
        "not_in",
        "contains",
        "starts_with",
        "ends_with",
        "is_null",
        "is_not_null",
    }

    # Supported logical operators
    LOGICAL_OPERATORS = {"and", "or", "not"}

    def evaluate(self, expression: dict[str, Any], context: dict[str, Any]) -> bool:
        """Evaluate an expression tree against context.

        Args:
            expression: Expression tree (e.g., {"and": [{"field": "amount", "op": ">",
                "value": 10000}]})
            context: Execution context with field values

        Returns:
            Boolean result of evaluation
        """
        if not expression:
            return True

        return self._eval_node(expression, context)

    def _eval_node(self, node: Any, context: dict[str, Any]) -> bool:
        """Recursively evaluate a node in the expression tree."""
        if isinstance(node, dict):
            # Support both {"field": ..., "op": ..., "value": ...} and {op: {...}} forms.
            if "field" in node and "op" in node:
                op = node["op"]
                if op in self.COMPARISON_OPERATORS:
                    return self._eval_comparison(op, node, context)
                return False
            for op, value in node.items():
                if op in self.LOGICAL_OPERATORS:
                    return self._eval_logical(op, value, context)
                elif op in self.COMPARISON_OPERATORS:
                    return self._eval_comparison(op, value, context)
            return False
        elif isinstance(node, list):
            # Implicit AND for arrays at root
            return all(self._eval_node(item, context) for item in node)
        else:
            # Primitive value - truthiness
            return bool(node)

    def _eval_logical(self, op: str, value: Any, context: dict[str, Any]) -> bool:
        """Evaluate logical operator."""
        if op == "and":
            if not isinstance(value, list):
                return False
            return all(self._eval_node(item, context) for item in value)
        elif op == "or":
            if not isinstance(value, list):
                return False
            return any(self._eval_node(item, context) for item in value)
        elif op == "not":
            return not self._eval_node(value, context)
        return False

    def _eval_comparison(self, op: str, value: Any, context: dict[str, Any]) -> bool:
        """Evaluate comparison operator."""
        if not isinstance(value, dict) or "field" not in value:
            return False

        field_path = value["field"]
        compare_value = value.get("value")
        actual_value = self._get_field_value(field_path, context)

        if op == "=":
            return actual_value == compare_value
        elif op == "!=":
            return actual_value != compare_value
        elif op == ">":
            return self._compare_values(actual_value, compare_value) > 0
        elif op == ">=":
            return self._compare_values(actual_value, compare_value) >= 0
        elif op == "<":
            return self._compare_values(actual_value, compare_value) < 0
        elif op == "<=":
            return self._compare_values(actual_value, compare_value) <= 0
        elif op == "in":
            if not isinstance(compare_value, list):
                return False
            return actual_value in compare_value
        elif op == "not_in":
            if not isinstance(compare_value, list):
                return False
            return actual_value not in compare_value
        elif op == "contains":
            return str(compare_value) in str(actual_value)
        elif op == "starts_with":
            return str(actual_value).startswith(str(compare_value))
        elif op == "ends_with":
            return str(actual_value).endswith(str(compare_value))
        elif op == "is_null":
            return actual_value is None
        elif op == "is_not_null":
            return actual_value is not None
        return False

    def _get_field_value(self, path: str, context: dict[str, Any]) -> Any:
        """Extract value from context using dot notation path.

        Examples:
            "amount" -> context["amount"]
            "task.data.approver" -> context["task"]["data"]["approver"]
            "approval.amount" -> context["approval"]["amount"]
        """
        if not path:
            return None

        parts = path.split(".")
        value: Any = context

        for part in parts:
            if isinstance(value, dict):
                value = value.get(part)
            else:
                return None

            if value is None:
                return None

        return value

    def _compare_values(self, a: Any, b: Any) -> int:
        """Compare two values, handling None and type differences."""
        if a is None and b is None:
            return 0
        if a is None:
            return -1
        if b is None:
            return 1

        # Try numeric comparison
        try:
            return (float(a) > float(b)) - (float(a) < float(b))
        except (TypeError, ValueError):
            pass

        # Try string comparison
        try:
            return (str(a) > str(b)) - (str(a) < str(b))
        except Exception:
            return 0

    def validate_expression(self, expression: dict[str, Any]) -> list[str]:
        """Validate expression structure and return list of errors."""
        errors = []

        def check_node(node: Any, path: str = "") -> None:
            if isinstance(node, dict):
                for op, value in node.items():
                    if op in self.LOGICAL_OPERATORS:
                        if op in ("and", "or"):
                            if not isinstance(value, list):
                                errors.append(f"{path}.{op}: must be array")
                            else:
                                for i, item in enumerate(value):
                                    check_node(item, f"{path}.{op}[{i}]")
                        elif op == "not":
                            check_node(value, f"{path}.{op}")
                    elif op in self.COMPARISON_OPERATORS:
                        if not isinstance(value, dict):
                            errors.append(f"{path}.{op}: must be object")
                        elif "field" not in value:
                            errors.append(f"{path}.{op}: missing 'field'")
                        elif op not in ("is_null", "is_not_null") and "value" not in value:
                            errors.append(f"{path}.{op}: missing 'value'")
                    else:
                        errors.append(f"{path}: unknown operator '{op}'")
            elif isinstance(node, list):
                for i, item in enumerate(node):
                    check_node(item, f"{path}[{i}]")

        check_node(expression)
        return errors

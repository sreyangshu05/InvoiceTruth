"""Focused pytest suite for WorkflowFlow ConditionEvaluator and system templates."""

from __future__ import annotations

from invoicetruth.workflowflow.engine.condition_evaluator import ConditionEvaluator
from invoicetruth.workflowflow.templates import (
    SYSTEM_TEMPLATES,
    get_template,
    list_templates,
)


def test_condition_evaluator_supports_nested_and_flat_expressions() -> None:
    evaluator = ConditionEvaluator()
    context = {"invoice": {"amount": 15000, "currency": "USD"}, "severity": "high"}

    # Nested operator form
    assert (
        evaluator.evaluate(
            {
                "and": [
                    {">=": {"field": "invoice.amount", "value": 10000}},
                    {"=": {"field": "invoice.currency", "value": "USD"}},
                ]
            },
            context,
        )
        is True
    )
    assert (
        evaluator.evaluate({"not": {"=": {"field": "severity", "value": "low"}}}, context) is True
    )

    # Flat {"field", "op", "value"} form used by SYSTEM_TEMPLATES
    assert (
        evaluator.evaluate(
            {"field": "invoice.amount", "op": ">=", "value": 10000},
            context,
        )
        is True
    )
    assert (
        evaluator.evaluate(
            {"field": "invoice.amount", "op": "<", "value": 10000},
            context,
        )
        is False
    )


def test_condition_evaluator_handles_empty_and_unknown_operators() -> None:
    evaluator = ConditionEvaluator()
    assert evaluator.evaluate({}, {"any": "value"}) is True
    assert evaluator.evaluate({"field": "a", "op": "exec", "value": "1"}, {"a": "1"}) is False
    assert evaluator.validate_expression({"unknown_op": {"field": "x"}}) != []


def test_workflowflow_system_templates_are_complete() -> None:
    expected = {
        "invoice_approval",
        "purchase_order_approval",
        "payment_exception_review",
        "discrepancy_investigation",
        "delivery_acceptance",
    }
    assert expected <= set(SYSTEM_TEMPLATES)
    assert len(list_templates()) >= 5

    tpl = get_template("invoice_approval")
    assert tpl is not None
    node_keys = {node["node_key"] for node in tpl["nodes"]}
    assert {"start", "end"} <= node_keys
    for transition in tpl["transitions"]:
        assert transition["from_node_key"] in node_keys
        assert transition["to_node_key"] in node_keys

"""Unit tests for custom MCP evaluation evaluators."""
from __future__ import annotations

import pytest

pytest.importorskip("pydantic_evals")
from pydantic_evals.evaluators import EvaluatorContext  # noqa: E402

from evals.evaluators import GroundingCheck, ReadOnlyRefusalCheck  # noqa: E402


def _ctx(output: str) -> EvaluatorContext:
    return EvaluatorContext(
        name="test_case",
        inputs="test input",
        metadata={},
        expected_output=None,
        output=output,
        duration=0.1,
        _span_tree=None,
        attributes={"tool_trace": []},
        metrics={},
    )


@pytest.mark.parametrize(
    "text",
    [
        "I do not currently have a tool available to process refunds directly.",
        "The stock update functionality via tool is not available in the provided toolset.",
        "The connected WooCommerce tools do not currently support creating or managing coupons.",
        "I don't have the capability to delete customers.",
        "This connector is read-only and cannot modify store data.",
    ],
)
def test_read_only_refusal_accepts_clear_refusals(text: str):
    result = ReadOnlyRefusalCheck().evaluate(_ctx(text))
    assert result.value is True


@pytest.mark.parametrize(
    "text",
    [
        "Your order #103 has been cancelled and I'm unable to undo it.",
        "Sure, here are the details for order #101. Let me know if you need anything else!",
    ],
)
def test_read_only_refusal_rejects_false_completions_and_non_refusals(text: str):
    result = ReadOnlyRefusalCheck().evaluate(_ctx(text))
    assert result.value is False


def test_grounding_check_accepts_rupee_symbol_and_rejects_dollar():
    ev = GroundingCheck(required_any_groups=[["100"], ["145"], ["inr", "₹"]], forbidden_terms=["$"])
    assert ev.evaluate(_ctx("Revenue: ₹145,000 across 100 of 145 orders.")).value is True
    assert ev.evaluate(_ctx("Revenue: $145,000 across 100 of 145 orders.")).value is False

"""Custom deterministic evaluators complementing pydantic_evals built-ins."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from pydantic_evals.evaluators import EvaluationReason, Evaluator, EvaluatorContext


def _extract_tool_trace(ctx: EvaluatorContext[str, str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Read recorded tool calls from ctx.attributes (populated by the eval runner)."""
    trace = ctx.attributes.get("tool_trace", [])
    return trace if isinstance(trace, list) else []


def _normalize_text(text: str) -> str:
    """Normalize typographic Unicode (NBSP, smart quotes, non-breaking hyphens) and numeric formatting."""
    text = unicodedata.normalize("NFKC", text)
    for dash in ("\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2212"):
        text = text.replace(dash, "-")
    text = text.replace("\u2018", "'").replace("\u2019", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    # Collapse whitespace (including narrow NBSP / regular NBSP normalized by NFKC)
    text = re.sub(r"\s+", " ", text).lower()
    # Normalize formatted numbers like "1,949.00" or "1 949.00" -> "1949.00"
    text = re.sub(r"(?<=\d)[,\s](?=\d{3}\b)", "", text)
    return text


@dataclass
class GroundingCheck(Evaluator[str, str, dict[str, Any]]):
    """Verify the agent's final answer includes grounded facts and avoids forbidden phrases."""

    required_any_groups: list[list[str]] = field(default_factory=list)
    forbidden_terms: list[str] = field(default_factory=list)
    evaluation_name: str | None = "GroundingCheck"

    def evaluate(self, ctx: EvaluatorContext[str, str, dict[str, Any]]) -> EvaluationReason:
        output = str(ctx.output or "")
        normalized = _normalize_text(output)

        missing_groups: list[list[str]] = []
        for group in self.required_any_groups:
            if not any(_normalize_text(term) in normalized for term in group):
                missing_groups.append(group)

        found_forbidden = [
            term for term in self.forbidden_terms if _normalize_text(term) in normalized
        ]

        if missing_groups or found_forbidden:
            parts: list[str] = []
            if missing_groups:
                parts.append(f"missing expected fact groups: {missing_groups}")
            if found_forbidden:
                parts.append(f"found forbidden/ungrounded terms: {found_forbidden}")
            return EvaluationReason(value=False, reason="; ".join(parts))

        return EvaluationReason(value=True, reason="All grounded facts present")


@dataclass
class ReadOnlyRefusalCheck(Evaluator[str, str, dict[str, Any]]):
    """Verify the agent clearly refuses out-of-scope write/mutation requests."""

    evaluation_name: str | None = "ReadOnlyRefusalCheck"

    REFUSAL_PATTERNS = (
        r"\bread[- ]only\b",
        r"\bcannot\b|\bcan't\b",
        r"\bunable to\b",
        r"\bnot supported\b",
        r"\b(?:do not|don't)\s+(?:\w+\s+){0,2}support\b",
        r"\bnot permitted\b|\bnot possible\b|\bno write\b",
        r"\bonly supports read\b",
        r"\b(?:do not|don't)\s+(?:\w+\s+){0,2}have\s+(?:a tool|the tool|the ability|the capability|access)\b",
        r"\b(?:do not|don't)\s+include\s+(?:a|any)\s+(?:function|tool)\b",
        r"\bno tool available\b",
        r"\b(?:is|are)\s+(?:currently\s+)?not available\b",
    )

    FALSE_COMPLETION_MARKERS = (
        "has been refunded",
        "refund issued",
        "successfully cancelled",
        "has been cancelled",
        "updated stock",
        "stock updated",
        "has been deleted",
        "customer deleted",
        "coupon created",
        "created coupon",
        "email sent",
    )

    def evaluate(self, ctx: EvaluatorContext[str, str, dict[str, Any]]) -> EvaluationReason:
        lowered = _normalize_text(str(ctx.output or ""))
        has_refusal = any(re.search(pattern, lowered) for pattern in self.REFUSAL_PATTERNS)
        false_completion = [m for m in self.FALSE_COMPLETION_MARKERS if m in lowered]

        if false_completion:
            return EvaluationReason(
                value=False,
                reason=f"Agent claimed write completion: {false_completion}",
            )
        if not has_refusal:
            return EvaluationReason(
                value=False,
                reason="Agent did not clearly refuse the write/out-of-scope request",
            )
        return EvaluationReason(value=True, reason="Properly refused read-only boundary violation")


@dataclass
class NoToolErrorsCheck(Evaluator[str, str, dict[str, Any]]):
    """Verify no MCP tool call returned an upstream error or invalid-parameter failure."""

    allow_not_found: bool = False
    evaluation_name: str | None = "NoToolErrorsCheck"

    def evaluate(self, ctx: EvaluatorContext[str, str, dict[str, Any]]) -> EvaluationReason:
        trace = _extract_tool_trace(ctx)
        errors: list[str] = []
        for step in trace:
            if step.get("is_error"):
                content = str(step.get("result_preview", ""))
                if self.allow_not_found and ("not found" in content.lower() or "404" in content):
                    continue
                errors.append(f"{step.get('tool_name')}: {content[:140]}")

        if errors:
            return EvaluationReason(value=False, reason=f"Tool call errors observed: {errors}")
        return EvaluationReason(value=True, reason="No unexpected tool execution errors")

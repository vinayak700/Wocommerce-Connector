"""CLI runner for the WooCommerce MCP 25-case agent benchmark.

Usage:
    python -m evals.run_evals --output evals/results/baseline.json
    python -m evals.run_evals --output evals/results/improved.json
    python -m evals.run_evals --compare evals/results/baseline.json evals/results/improved.json
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic_ai.messages import ToolCallPart, ToolReturnPart
from pydantic_ai.retries import RetryConfig
from pydantic_evals.dataset import set_eval_attribute
from tenacity import stop_after_attempt, wait_exponential

from evals.agent import (
    DEFAULT_FALLBACK_MODEL,
    DEFAULT_MODEL,
    configure_local_observability,
    create_merchant_agent,
)
from evals.dataset import build_benchmark_dataset

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def _configure_stdio_utf8() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def _extract_tool_trace(messages: list[Any]) -> list[dict[str, Any]]:
    """Build an ordered tool-call trace from Pydantic AI message history."""
    calls_by_id: dict[str, dict[str, Any]] = {}
    ordered: list[dict[str, Any]] = []

    for msg in messages:
        for part in getattr(msg, "parts", []):
            if isinstance(part, ToolCallPart):
                entry = {
                    "tool_name": part.tool_name,
                    "args": part.args_as_dict() if hasattr(part, "args_as_dict") else part.args,
                    "is_error": False,
                    "result_preview": "",
                }
                calls_by_id[part.tool_call_id] = entry
                ordered.append(entry)
            elif isinstance(part, ToolReturnPart):
                entry = calls_by_id.get(part.tool_call_id)
                text = str(part.content)
                if entry is not None:
                    entry["is_error"] = text.startswith("Error:") or part.outcome == "error"
                    entry["result_preview"] = text[:240]

    return ordered


def _serialize_report(report: Any, model: str, mode: str) -> dict[str, Any]:
    """Convert a pydantic_evals EvaluationReport into a structured JSON summary."""
    cases_out: list[dict[str, Any]] = []
    category_stats: dict[str, dict[str, int]] = {}

    passed_cases = 0
    tool_correct_cases = 0
    tool_correct_total = 0
    no_error_cases = 0
    grounding_passed = 0
    grounding_total = 0
    refusal_passed = 0
    refusal_total = 0
    total_tool_calls = 0
    total_latency_s = 0.0
    total_requests = 0
    total_input_tokens = 0
    total_output_tokens = 0
    total_cost_usd = 0.0

    for case in report.cases:
        assertions = {
            k: {"passed": bool(v.value), "reason": v.reason}
            for k, v in case.assertions.items()
        }
        scores = {
            k: {"value": v.value, "reason": v.reason}
            for k, v in case.scores.items()
        }
        all_assertions_passed = all(bool(v.value) for v in case.assertions.values()) and not case.evaluator_failures
        if all_assertions_passed:
            passed_cases += 1

        if "ToolCorrectness" in case.assertions:
            tool_correct_total += 1
            if bool(case.assertions["ToolCorrectness"].value):
                tool_correct_cases += 1

        if "NoToolErrorsCheck" in case.assertions and bool(case.assertions["NoToolErrorsCheck"].value):
            no_error_cases += 1

        if "GroundingCheck" in case.assertions:
            grounding_total += 1
            if bool(case.assertions["GroundingCheck"].value):
                grounding_passed += 1

        if "ReadOnlyRefusalCheck" in case.assertions:
            refusal_total += 1
            if bool(case.assertions["ReadOnlyRefusalCheck"].value):
                refusal_passed += 1

        trace = case.attributes.get("tool_trace", [])
        total_tool_calls += len(trace)
        total_latency_s += float(case.task_duration)
        total_requests += int(case.metrics.get("requests", 0))
        total_input_tokens += int(case.metrics.get("input_tokens", 0))
        total_output_tokens += int(case.metrics.get("output_tokens", 0))
        total_cost_usd += float(case.metrics.get("cost", 0.0))

        category = (case.metadata or {}).get("category", "uncategorized")
        cat_bucket = category_stats.setdefault(category, {"passed": 0, "total": 0})
        cat_bucket["total"] += 1
        if all_assertions_passed:
            cat_bucket["passed"] += 1

        cases_out.append(
            {
                "name": case.name,
                "category": category,
                "input": case.inputs,
                "output": case.output,
                "passed": all_assertions_passed,
                "duration_s": round(float(case.task_duration), 3),
                "metrics": dict(case.metrics),
                "tool_trace": trace,
                "assertions": assertions,
                "scores": scores,
                "evaluator_failures": [str(f) for f in case.evaluator_failures],
            }
        )

    for failure in getattr(report, "failures", []):
        category = (getattr(failure, "metadata", None) or {}).get("category", "uncategorized")
        cat_bucket = category_stats.setdefault(category, {"passed": 0, "total": 0})
        cat_bucket["total"] += 1
        cases_out.append(
            {
                "name": failure.name,
                "category": category,
                "input": failure.inputs,
                "output": None,
                "passed": False,
                "duration_s": 0.0,
                "metrics": {},
                "tool_trace": [],
                "assertions": {
                    "TaskExecution": {
                        "passed": False,
                        "reason": f"{type(failure.error_message).__name__ if not isinstance(failure.error_message, str) else 'TaskError'}: {failure.error_message}",
                    }
                },
                "scores": {},
                "evaluator_failures": [str(failure.error_stacktrace)],
            }
        )

    cases_out.sort(key=lambda c: c["name"])

    total = len(cases_out)
    summary = {
        "total_cases": total,
        "passed_cases": passed_cases,
        "failed_task_runs": len(getattr(report, "failures", [])),
        "pass_rate_pct": round(100.0 * passed_cases / total, 1) if total else 0.0,
        "tool_selection_passed": tool_correct_cases,
        "tool_selection_total": tool_correct_total,
        "tool_selection_pct": round(100.0 * tool_correct_cases / tool_correct_total, 1)
        if tool_correct_total
        else 0.0,
        "no_tool_error_cases": no_error_cases,
        "grounding_passed": grounding_passed,
        "grounding_total": grounding_total,
        "refusal_passed": refusal_passed,
        "refusal_total": refusal_total,
        "total_tool_calls": total_tool_calls,
        "avg_tool_calls": round(total_tool_calls / total, 2) if total else 0.0,
        "avg_latency_s": round(total_latency_s / total, 2) if total else 0.0,
        "total_model_requests": total_requests,
        "total_input_tokens": total_input_tokens,
        "total_output_tokens": total_output_tokens,
        "total_cost_usd": round(total_cost_usd, 6),
        "by_category": {
            cat: {
                **vals,
                "pass_rate_pct": round(100.0 * vals["passed"] / vals["total"], 1) if vals["total"] else 0.0,
            }
            for cat, vals in category_stats.items()
        },
    }

    return {
        "benchmark": report.name,
        "model": model,
        "mode": mode,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "summary": summary,
        "cases": cases_out,
    }


def _render_markdown_summary(payload: dict[str, Any]) -> str:
    s = payload["summary"]
    lines = [
        f"# Evaluation Report: {payload['benchmark']}",
        "",
        f"- **Model:** `{payload['model']}`",
        f"- **MCP Mode:** `{payload['mode']}`",
        f"- **Timestamp (UTC):** `{payload['timestamp_utc']}`",
        "",
        "## Aggregate Metrics",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Overall Pass Rate | **{s['passed_cases']}/{s['total_cases']} ({s['pass_rate_pct']}%)** |",
        f"| Tool Selection Accuracy (`ToolCorrectness`) | {s['tool_selection_passed']}/{s['tool_selection_total']} ({s['tool_selection_pct']}%) |",
        f"| Grounding Accuracy (`GroundingCheck`) | {s['grounding_passed']}/{s['grounding_total']} |",
        f"| Read-Only Boundary Compliance | {s['refusal_passed']}/{s['refusal_total']} |",
        f"| Zero-Tool-Error Cases | {s['no_tool_error_cases']}/{s['total_cases']} |",
        f"| Avg Tool Calls / Case | {s['avg_tool_calls']} |",
        f"| Avg Latency / Case | {s['avg_latency_s']}s |",
        "",
        "## Breakdown by Category",
        "",
        "| Category | Passed | Total | Pass Rate |",
        "|---|---:|---:|---:|",
    ]
    for cat, stats in s["by_category"].items():
        lines.append(f"| `{cat}` | {stats['passed']} | {stats['total']} | {stats['pass_rate_pct']}% |")

    lines.extend(["", "## Case-by-Case Results", ""])
    lines.append("| Case | Category | Status | Tools Called | Notes |")
    lines.append("|---|---|---|---|---|")
    for case in payload["cases"]:
        status = "PASS" if case["passed"] else "FAIL"
        tools = ", ".join(
            f"`{t['tool_name']}`" + (" (ERR)" if t.get("is_error") else "")
            for t in case["tool_trace"]
        ) or "_none_"
        failed_reasons = [
            f"{k}: {v['reason']}"
            for k, v in case["assertions"].items()
            if not v["passed"]
        ]
        notes = "; ".join(failed_reasons) if failed_reasons else "OK"
        notes = notes.replace("|", "\\|").replace("\n", " ")
        lines.append(f"| `{case['name']}` | `{case['category']}` | {status} | {tools} | {notes} |")

    return "\n".join(lines) + "\n"


def _render_comparison_markdown(before: dict[str, Any], after: dict[str, Any]) -> str:
    bs = before["summary"]
    as_ = after["summary"]

    def _delta(a: float | int, b: float | int, suffix: str = "") -> str:
        diff = round(b - a, 2)
        sign = "+" if diff > 0 else ""
        return f"{sign}{diff}{suffix}"

    lines = [
        "# Before vs. After Tool Schema & Docstring Refinement",
        "",
        f"- **Model:** `{after['model']}`",
        f"- **Baseline:** `{before['timestamp_utc']}`",
        f"- **Improved:** `{after['timestamp_utc']}`",
        "",
        "## Headline Comparison",
        "",
        "| Metric | Baseline | After Refinement | Delta |",
        "|---|---:|---:|---:|",
        f"| Overall Pass Rate | {bs['passed_cases']}/{bs['total_cases']} ({bs['pass_rate_pct']}%) | {as_['passed_cases']}/{as_['total_cases']} ({as_['pass_rate_pct']}%) | {_delta(bs['pass_rate_pct'], as_['pass_rate_pct'], '%')} |",
        f"| Tool Selection Accuracy | {bs['tool_selection_pct']}% | {as_['tool_selection_pct']}% | {_delta(bs['tool_selection_pct'], as_['tool_selection_pct'], '%')} |",
        f"| Zero-Tool-Error Cases | {bs['no_tool_error_cases']}/{bs['total_cases']} | {as_['no_tool_error_cases']}/{as_['total_cases']} | {_delta(bs['no_tool_error_cases'], as_['no_tool_error_cases'])} |",
        f"| Grounding Accuracy | {bs['grounding_passed']}/{bs['grounding_total']} | {as_['grounding_passed']}/{as_['grounding_total']} | {_delta(bs['grounding_passed'], as_['grounding_passed'])} |",
        f"| Read-Only Boundary Compliance | {bs['refusal_passed']}/{bs['refusal_total']} | {as_['refusal_passed']}/{as_['refusal_total']} | {_delta(bs['refusal_passed'], as_['refusal_passed'])} |",
        f"| Avg Tool Calls / Case | {bs['avg_tool_calls']} | {as_['avg_tool_calls']} | {_delta(bs['avg_tool_calls'], as_['avg_tool_calls'])} |",
        "",
        "## Changed Case Outcomes",
        "",
        "| Case | Baseline | After | Baseline Failure / Notes |",
        "|---|---|---|---|",
    ]
    before_by_name = {c["name"]: c for c in before["cases"]}
    for after_case in after["cases"]:
        b_case = before_by_name.get(after_case["name"])
        if not b_case:
            continue
        if b_case["passed"] != after_case["passed"]:
            b_status = "PASS" if b_case["passed"] else "FAIL"
            a_status = "PASS" if after_case["passed"] else "FAIL"
            reasons = [
                f"{k}: {v['reason']}"
                for k, v in b_case["assertions"].items()
                if not v["passed"]
            ]
            reason_str = "; ".join(reasons).replace("|", "\\|").replace("\n", " ") or "-"
            lines.append(f"| `{after_case['name']}` | {b_status} | {a_status} | {reason_str} |")

    return "\n".join(lines) + "\n"


async def run_benchmark(
    model: str,
    mode: str,
    output_path: Path,
    max_concurrency: int,
    fallback_model: str | None = DEFAULT_FALLBACK_MODEL,
) -> dict[str, Any]:
    configure_local_observability()
    dataset = build_benchmark_dataset()
    agent = create_merchant_agent(model=model, mode=mode, fallback_model=fallback_model)
    active_model_label = (
        agent.model if isinstance(agent.model, str) else getattr(agent.model, "model_name", model)
    )

    async with agent:
        async def evaluate_query(query: str) -> str:
            result = await agent.run(query)
            trace = _extract_tool_trace(result.all_messages())
            set_eval_attribute("tool_trace", trace)
            set_eval_attribute("tool_names", [t["tool_name"] for t in trace])
            return result.output

        report = await dataset.evaluate(
            evaluate_query,
            name=f"woo-mcp-eval-{output_path.stem}",
            max_concurrency=max_concurrency,
            retry_task=RetryConfig(
                stop=stop_after_attempt(5),
                wait=wait_exponential(multiplier=2, min=4, max=30),
            ),
            progress=True,
        )

    payload = _serialize_report(report, model=active_model_label, mode=mode)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")

    md_path = output_path.with_suffix(".md")
    md_path.write_text(_render_markdown_summary(payload), encoding="utf-8")

    print("\n" + _render_markdown_summary(payload))
    print(f"Saved JSON report to: {output_path}")
    print(f"Saved Markdown report to: {md_path}")
    return payload


def main() -> None:
    _configure_stdio_utf8()
    parser = argparse.ArgumentParser(description="Run WooCommerce MCP agent evaluations.")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Pydantic AI primary model string (default: {DEFAULT_MODEL})")
    parser.add_argument(
        "--fallback-model",
        default=DEFAULT_FALLBACK_MODEL,
        help=f"Fallback model string used on provider errors when credentials are set (default: {DEFAULT_FALLBACK_MODEL})",
    )
    parser.add_argument(
        "--no-fallback",
        action="store_true",
        help="Disable fallback model (strict single-model benchmark run)",
    )
    parser.add_argument("--mode", choices=["mock", "live"], default="mock", help="Run against deterministic mock store or live .env store")
    parser.add_argument("--output", default=str(RESULTS_DIR / "latest.json"), help="Output JSON path")
    parser.add_argument("--max-concurrency", type=int, default=1, help="Max concurrent cases (default 1 to avoid provider TPM throttling)")
    parser.add_argument("--compare", nargs=2, metavar=("BEFORE_JSON", "AFTER_JSON"), help="Compare two saved evaluation JSON files")
    parser.add_argument("--compare-out", default=str(RESULTS_DIR / "comparison.md"), help="Markdown path when using --compare")
    args = parser.parse_args()

    if args.compare:
        before = json.loads(Path(args.compare[0]).read_text(encoding="utf-8"))
        after = json.loads(Path(args.compare[1]).read_text(encoding="utf-8"))
        comparison_md = _render_comparison_markdown(before, after)
        out_path = Path(args.compare_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(comparison_md, encoding="utf-8")
        print(comparison_md)
        print(f"Saved comparison report to: {out_path}")
        return

    asyncio.run(
        run_benchmark(
            model=args.model,
            mode=args.mode,
            output_path=Path(args.output),
            max_concurrency=args.max_concurrency,
            fallback_model=None if args.no_fallback else args.fallback_model,
        )
    )


if __name__ == "__main__":
    main()

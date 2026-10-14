"""Comparative benchmark runner evaluating ReAct, Plan-then-Execute, and Hybrid harnesses on UIT LLM.

This script executes all three harness designs using live UIT LLM (https://llm.uit.edu.vn/*),
generating structured metrics and comparison tables ideal for report writing and architecture citations.
"""

import sys
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from flight_agent.core.harness_hybrid import HybridFlightHarness
from flight_agent.core.harness_plan import PlanThenExecuteFlightHarness
from flight_agent.core.harness_react import ReActFlightHarness
from flight_agent.llm.provider import get_llm
from flight_agent.models.constraints import FlightConstraints
from flight_agent.tools.mock_database import MockFlightDatabase


@dataclass
class BenchmarkRecord:
    """Benchmark result row for comparative analysis."""

    harness_name: str
    scenario: str
    status: str
    verified_done: bool
    model_calls: int
    tool_calls: int
    denied_calls: int
    summary_excerpt: str


def run_benchmark() -> list[BenchmarkRecord]:
    """Runs cross-architecture evaluation across canonical scenarios on UIT LLM.

    Returns:
        List of BenchmarkRecord rows.
    """
    scenarios = [
        ("standard_success", "Compliant morning flight exists"),
        ("price_violation_only", "Morning flights exceed max price"),
    ]

    records: list[BenchmarkRecord] = []

    for sc_name, desc in scenarios:
        constraints = FlightConstraints(
            origin="SGN",
            destination="DAD",
            date="2026-10-07",
            depart_before="12:00",
            max_price_vnd=2_000_000,
            passenger_name="Nguyen Van A",
            passenger_email="nguyenvana@example.com",
        )

        # 1. ReAct
        db_react = MockFlightDatabase(scenario=sc_name)
        model_react = get_llm(temperature=0.0)
        harness_react = ReActFlightHarness(model=model_react, db=db_react)
        res_react = harness_react.run(constraints)
        records.append(
            BenchmarkRecord(
                harness_name="ReAct",
                scenario=sc_name,
                status=res_react.status.value,
                verified_done=res_react.is_done,
                model_calls=res_react.total_model_calls,
                tool_calls=res_react.total_tool_calls,
                denied_calls=res_react.denied_tool_calls,
                summary_excerpt=res_react.summary[:50] + "...",
            )
        )

        # 2. Plan-then-Execute
        db_plan = MockFlightDatabase(scenario=sc_name)
        model_plan = get_llm(temperature=0.0)
        harness_plan = PlanThenExecuteFlightHarness(model=model_plan, db=db_plan)
        res_plan = harness_plan.run(constraints)
        records.append(
            BenchmarkRecord(
                harness_name="Plan-then-Execute",
                scenario=sc_name,
                status=res_plan.status.value,
                verified_done=res_plan.is_done,
                model_calls=res_plan.total_model_calls,
                tool_calls=res_plan.total_tool_calls,
                denied_calls=res_plan.denied_tool_calls,
                summary_excerpt=res_plan.summary[:50] + "...",
            )
        )

        # 3. Hybrid
        db_hybrid = MockFlightDatabase(scenario=sc_name)
        model_hybrid = get_llm(temperature=0.0)
        harness_hybrid = HybridFlightHarness(model=model_hybrid, db=db_hybrid)
        res_hybrid = harness_hybrid.run(constraints)
        records.append(
            BenchmarkRecord(
                harness_name="Hybrid",
                scenario=sc_name,
                status=res_hybrid.status.value,
                verified_done=res_hybrid.is_done,
                model_calls=res_hybrid.total_model_calls,
                tool_calls=res_hybrid.total_tool_calls,
                denied_calls=res_hybrid.denied_tool_calls,
                summary_excerpt=res_hybrid.summary[:50] + "...",
            )
        )

    return records


def print_markdown_table(records: list[BenchmarkRecord]) -> None:
    """Renders benchmark records as a GitHub-flavored Markdown table.

    Args:
        records: Collection of BenchmarkRecord items.
    """
    print("\n### Cross-Harness Empirical Evaluation Benchmark (UIT LLM)\n")
    headers = [
        "Harness Design",
        "Scenario",
        "Outcome",
        "Verified In Ledger",
        "Model Calls",
        "Tool Calls",
        "Blocked Calls",
    ]
    col_fmt = "| {:<20} | {:<22} | {:<10} | {:<18} | {:<11} | {:<10} | {:<13} |"
    divider = (
        "|-"
        + "-|-".join(
            ["-" * 20, "-" * 22, "-" * 10, "-" * 18, "-" * 11, "-" * 10, "-" * 13]
        )
        + "-|"
    )

    print(col_fmt.format(*headers))
    print(divider)
    for r in records:
        print(
            col_fmt.format(
                r.harness_name,
                r.scenario,
                r.status,
                str(r.verified_done),
                r.model_calls,
                r.tool_calls,
                r.denied_calls,
            )
        )
    print()


if __name__ == "__main__":
    records = run_benchmark()
    print_markdown_table(records)

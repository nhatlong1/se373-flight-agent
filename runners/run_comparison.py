"""Master comparative benchmark runner for the three FlightAgent harness designs.

Aggregates three evaluation layers into unified Markdown tables:

1. **Canonical scenarios** (executed here): 4 database scenarios x 3 harnesses,
   with one JSONL trace per run (``traces/<harness>_<scenario>.jsonl``).
2. **Linguistic persona variants** (produced by ``run_linguistic_variants.py``):
   read from ``traces/SUMMARY_LINGUISTIC.md`` when present.
3. **Dynamic adaptivity benchmark** (produced by ``run_adaptivity_benchmark.py``):
   read from ``traces/SUMMARY_ADAPTIVITY.md`` when present.

Usage::

    .\\.venv\\Scripts\\python.exe runners/run_comparison.py --workers 4
    .\\.venv\\Scripts\\python.exe runners/run_comparison.py --no-canonical
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from flight_agent.core.harness_hybrid import HybridFlightHarness
from flight_agent.core.harness_plan import PlanThenExecuteFlightHarness
from flight_agent.core.harness_react import ReActFlightHarness
from flight_agent.harness.jsonl_tracer import JSONLTracer
from flight_agent.harness.verifier import HarnessVerifier
from flight_agent.llm.provider import get_active_provider_info, get_llm
from flight_agent.models.constraints import FlightConstraints
from flight_agent.tools.mock_database import MockFlightDatabase

TRACES_DIR: Path = PROJECT_ROOT / "traces"

HARNESS_SLUGS: dict[str, str] = {
    "ReAct": "react",
    "Plan-then-Execute": "plan",
    "Hybrid": "hybrid",
}

SCENARIOS: list[tuple[str, str]] = [
    ("standard_success", "Compliant morning flight exists"),
    ("price_violation_only", "Morning flights exceed max price"),
    ("time_violation_only", "All flights depart after cutoff"),
    ("sold_out", "Compliant flight has zero seats"),
]

CONSTRAINTS = FlightConstraints(
    origin="SGN",
    destination="DAD",
    date="2026-10-07",
    depart_before="12:00",
    max_price_vnd=2_000_000,
    passenger_name="Nguyen Van A",
    passenger_email="nguyenvana@example.com",
)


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
    trace: str


def run_single(harness_name: str, scenario: str) -> BenchmarkRecord:
    """Executes one harness on one canonical scenario and writes its trace."""
    trace_path = TRACES_DIR / f"{HARNESS_SLUGS[harness_name]}_{scenario}.jsonl"
    tracer = JSONLTracer(trace_path, harness=harness_name, scenario=scenario)
    db = MockFlightDatabase(scenario=scenario)
    model = get_llm(temperature=0.0)
    if harness_name == "ReAct":
        harness: Any = ReActFlightHarness(model=model, db=db, tracer=tracer)
    elif harness_name == "Plan-then-Execute":
        harness = PlanThenExecuteFlightHarness(model=model, db=db, tracer=tracer)
    else:
        harness = HybridFlightHarness(model=model, db=db, tracer=tracer)
    try:
        result = harness.run(CONSTRAINTS)
    finally:
        tracer.close()
    is_done, _ = HarnessVerifier.verify_goal_satisfaction(CONSTRAINTS, db)
    return BenchmarkRecord(
        harness_name=harness_name,
        scenario=scenario,
        status=result.status.value,
        verified_done=is_done,
        model_calls=result.total_model_calls,
        tool_calls=result.total_tool_calls,
        denied_calls=result.denied_tool_calls,
        summary_excerpt=result.summary[:70] + ("..." if len(result.summary) > 70 else ""),
        trace=str(trace_path.relative_to(PROJECT_ROOT)),
    )


def run_benchmark(workers: int = 4) -> list[BenchmarkRecord]:
    """Runs the canonical scenario matrix across all harness designs.

    Args:
        workers: Concurrent harness executions.

    Returns:
        List of BenchmarkRecord rows.
    """
    jobs = [
        (harness_name, scenario)
        for scenario, _desc in SCENARIOS
        for harness_name in HARNESS_SLUGS
    ]
    records: list[BenchmarkRecord] = []
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(run_single, *job): job for job in jobs}
        for future in as_completed(futures):
            records.append(future.result())
    records.sort(key=lambda record: (record.scenario, record.harness_name))
    return records


def render_canonical(records: list[BenchmarkRecord]) -> list[str]:
    """Renders canonical benchmark records as a Markdown table."""
    lines = [
        "### Canonical scenarios: cross-harness evaluation",
        "",
        "| Harness design | Scenario | Outcome | Verified in ledger | Model calls | Tool calls | Blocked calls | Trace |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for record in records:
        lines.append(
            f"| {record.harness_name} | {record.scenario} | {record.status} | "
            f"{record.verified_done} | {record.model_calls} | {record.tool_calls} | "
            f"{record.denied_calls} | `{record.trace}` |"
        )
    return lines


def read_summary(name: str) -> list[str]:
    """Reads a previously generated summary section, if present."""
    path = TRACES_DIR / name
    if not path.exists():
        return [f"_{name} not found; run the corresponding runner first._", ""]
    return path.read_text(encoding="utf-8").splitlines()


def main(argv: list[str] | None = None) -> int:
    """Runs canonical scenarios and assembles the unified comparison document."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--no-canonical", action="store_true")
    args = parser.parse_args(argv)

    TRACES_DIR.mkdir(parents=True, exist_ok=True)
    provider = get_active_provider_info()

    sections: list[str] = [
        "# FlightAgent harness comparison",
        "",
        f"Model: `{provider['model']}` via `{provider['mode']}` at `{provider['base_url']}`.",
        "",
    ]

    if not args.no_canonical:
        print("Running canonical scenario matrix...")
        records = run_benchmark(workers=args.workers)
        canonical_lines = render_canonical(records)
        (TRACES_DIR / "SUMMARY_CANONICAL.md").write_text(
            "\n".join(canonical_lines) + "\n", encoding="utf-8"
        )
        sections.extend(canonical_lines)
        sections.append("")

    sections.extend(read_summary("SUMMARY_LINGUISTIC.md"))
    sections.append("")
    sections.extend(read_summary("SUMMARY_ADAPTIVITY.md"))
    sections.append("")
    sections.extend(read_summary("SUMMARY_SCRIPT1.md"))

    combined_path = TRACES_DIR / "HARNESS_COMPARISON_TABLES.md"
    combined_path.write_text("\n".join(sections) + "\n", encoding="utf-8")
    print("\n".join(sections))
    print(f"\nWrote {combined_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

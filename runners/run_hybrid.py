"""Demonstration runner for the Hybrid (Plan-then-ReAct) Flight Agent Harness using UIT LLM.

This script executes the Hybrid harness with live UIT LLM (https://llm.uit.edu.vn/*):
1. Success: Macro plan partitions into 4 stages; micro-ReAct loops execute and complete each stage -> verified.
2. Failure: Constraint violation during reservation stage -> harness blocks -> handoff report specifying stage.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from flight_agent.core.harness_hybrid import HybridFlightHarness
from flight_agent.llm.provider import get_active_provider_info, get_llm
from flight_agent.models.constraints import FlightConstraints
from flight_agent.tools.mock_database import MockFlightDatabase


def run_demonstration(scenario: str) -> None:
    """Runs a Hybrid harness session powered by active configured LLM.

    Args:
        scenario: 'standard_success' or 'price_violation_only'.
    """
    info = get_active_provider_info()
    print(f"\n{'=' * 70}")
    print(
        f"  RUNNING HYBRID (PLAN-THEN-REACT) HARNESS DEMO [{info['mode']} / {info['model']}]: Scenario = '{scenario}'"
    )
    print(f"{'=' * 70}")

    constraints = FlightConstraints(
        origin="SGN",
        destination="DAD",
        date="2026-10-07",
        depart_before="12:00",
        max_price_vnd=2_000_000,
        passenger_name="Nguyen Van A",
        passenger_email="nguyenvana@example.com",
    )

    db = MockFlightDatabase(scenario=scenario)
    model = get_llm(temperature=0.0)

    harness = HybridFlightHarness(model=model, db=db, stage_step_limit=4)
    print(f"Goal: {constraints.to_prompt()}\n")

    result = harness.run(constraints)

    print("--- Execution Trace ---")
    print(harness.audit.format_trace())

    print("\n--- Harness Result ---")
    print(f"Harness Design:    {result.harness_design}")
    print(f"Status:            {result.status.value}")
    print(f"Verified Done:     {result.is_done}")
    print(f"Total Model Calls: {result.total_model_calls}")
    print(f"Total Tool Calls:  {result.total_tool_calls}")
    print(f"Blocked Calls:     {result.denied_tool_calls}")
    print(f"Summary:           {result.summary}")

    if result.final_booking:
        b = result.final_booking
        print(
            f"\nFinal Booking Confirmed: {b.booking_code} | Flight: {b.flight_number} | Paid: {b.is_paid}"
        )

    if result.handoff:
        h = result.handoff
        print("\n[Handoff Escalation]")
        print(f"  Reason:              {h.reason}")
        print(f"  Done So Far:         {h.done_so_far}")
        print(f"  Violations:          {h.violations_observed}")
        print(f"  Actionable Question: {h.actionable_question}")


if __name__ == "__main__":
    run_demonstration("standard_success")
    run_demonstration("price_violation_only")

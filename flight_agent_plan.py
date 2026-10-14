"""Entry point for Plan-then-Execute Flight Agent Harness.

Execute this script directly:
    python flight_agent_plan.py
"""

from runners.run_plan import run_demonstration

if __name__ == "__main__":
    print("Executing Plan-then-Execute Flight Harness Demonstration...")
    run_demonstration("standard_success")
    run_demonstration("price_violation_only")

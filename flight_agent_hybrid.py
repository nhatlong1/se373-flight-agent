"""Entry point for Hybrid (Plan-then-ReAct) Flight Agent Harness.

Execute this script directly:
    python flight_agent_hybrid.py
"""

from runners.run_hybrid import run_demonstration

if __name__ == "__main__":
    print("Executing Hybrid (Plan-then-ReAct) Flight Harness Demonstration...")
    run_demonstration("standard_success")
    run_demonstration("price_violation_only")

"""Entry point for ReAct Flight Agent Harness.

Execute this script directly:
    python flight_agent_react.py
"""

from runners.run_react import run_demonstration

if __name__ == "__main__":
    print("Executing ReAct Flight Harness Demonstration...")
    run_demonstration("standard_success")
    run_demonstration("price_violation_only")

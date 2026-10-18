"""FlightAgent: A Modular, Type-Safe Flight Agent Harness with LangChain.

This package provides three distinct agent harness architectures:
1. ReAct: Step-by-step reasoning and action with pre-execution permission guardrails.
2. Plan-then-Execute: Decoupled global planning with deterministic, model-free execution.
3. Hybrid (Plan-then-ReAct): Macro-stage planning combined with bounded micro-ReAct loops.

Powered by UIT LLM (https://llm.uit.edu.vn/*) adapted via UITChatModel and UITToolMiddleware.
"""

from flight_agent.core import (
    HybridFlightHarness,
    PlanThenExecuteFlightHarness,
    ReActFlightHarness,
)
from flight_agent.harness import (
    AuditLogger,
    BaseFlightHarness,
    FlightDatabaseProtocol,
    HandoffEngine,
    HarnessVerifier,
    PermissionPolicy,
    PermissionPolicyProtocol,
)
from flight_agent.llm import UITChatModel, UITToolMiddleware, get_llm
from flight_agent.models import (
    BookingRecord,
    Flight,
    FlightConstraints,
    HandoffReport,
    HarnessResult,
    HarnessStatus,
    HybridPlan,
    HybridStage,
    HybridStageContext,
    PaymentMethod,
    PaymentStatus,
    PlanSchema,
    PlanStep,
)
from flight_agent.tools import (
    FlightToolKit,
    HookedDatabase,
    HookedPermissionPolicy,
    MockFlightDatabase,
)

__version__ = "1.0.0"

__all__ = [
    "AuditLogger",
    "BaseFlightHarness",
    "BookingRecord",
    "Flight",
    "FlightConstraints",
    "FlightDatabaseProtocol",
    "FlightToolKit",
    "HandoffEngine",
    "HandoffReport",
    "HarnessResult",
    "HarnessStatus",
    "HarnessVerifier",
    "HookedDatabase",
    "HookedPermissionPolicy",
    "HybridFlightHarness",
    "HybridPlan",
    "HybridStage",
    "HybridStageContext",
    "MockFlightDatabase",
    "PaymentMethod",
    "PaymentStatus",
    "PermissionPolicy",
    "PermissionPolicyProtocol",
    "PlanSchema",
    "PlanStep",
    "PlanThenExecuteFlightHarness",
    "ReActFlightHarness",
    "UITChatModel",
    "UITToolMiddleware",
    "get_llm",
]

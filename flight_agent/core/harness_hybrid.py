"""Hybrid (Plan-then-ReAct) Flight Agent Harness.

This module implements the Hybrid harness architecture. This architecture combines the
global foresight of hierarchical macro-planning with the dynamic local adaptability
of ReAct loops. Macro planning establishes semantic milestones (Discovery, Reservation,
Settlement, Verification), while bounded micro-ReAct agents execute within each stage
under strict tool scoping and harness guardrails.
"""

import json
from typing import TYPE_CHECKING, Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)

from flight_agent.harness.base_harness import BaseFlightHarness
from flight_agent.harness.jsonl_tracer import JSONLTracer
from flight_agent.harness.permission import (
    FlightDatabaseProtocol,
    PermissionPolicyProtocol,
)
from flight_agent.models.audit import HarnessResult, HarnessStatus
from flight_agent.models.constraints import FlightConstraints
from flight_agent.models.flight import Flight
from flight_agent.models.hybrid_stage import (
    HybridPlan,
    HybridStage,
    HybridStageContext,
    StageStatus,
    StageType,
)
from flight_agent.tools.flight_tools import FlightToolKit

if TYPE_CHECKING:
    from langchain_core.tools import BaseTool


class HybridFlightHarness(BaseFlightHarness):
    """Hybrid (Plan-then-ReAct) harness coordinating hierarchical stages with ReAct micro-loops.

    Attributes:
        model: Language model driving planning and micro-ReAct execution.
        stage_step_limit: Maximum micro-ReAct steps allocated per milestone stage.

    """

    def __init__(
        self,
        model: BaseChatModel,
        db: FlightDatabaseProtocol | None = None,
        permission_policy: PermissionPolicyProtocol | None = None,
        stage_step_limit: int = 4,
        tracer: JSONLTracer | None = None,
    ) -> None:
        """Initialise The Hybrid harness.

        Hybrid harness combines Plan-and-Execute efficiency with ReAct adaptability.

        Args:
            model: Chat model instance supporting tool calling.
            db: Optional FlightDatabaseProtocol instance.
            permission_policy: Optional PermissionPolicyProtocol instance.
            stage_step_limit: Step budget for each stage's micro-ReAct loop.
            tracer: Optional JSONLTracer recording structured execution events.

        """
        super().__init__(db=db, permission_policy=permission_policy, tracer=tracer)
        self.model: BaseChatModel = model
        self.stage_step_limit: int = stage_step_limit
        self.toolkit: FlightToolKit = FlightToolKit(self.db)
        self.tools: dict[str, BaseTool] = {t.name: t for t in self.toolkit.get_tools()}

    def _build_default_macro_plan(
        self,
        constraints: FlightConstraints,
        user_goal: str | None = None,
    ) -> HybridPlan:
        """Construct canonical semantic milestone plan for flight booking.

        Args:
            constraints: User booking constraints.
            user_goal: Optional natural-language prompt override.

        Returns:
            Configured HybridPlan with Discovery, Reservation, Settlement, Verification
                stages.

        """
        return HybridPlan(
            plan_id="macro-flight-plan-01",
            user_goal=user_goal if user_goal is not None else constraints.to_prompt(),
            stages=[
                HybridStage(
                    stage_id=1,
                    stage_type=StageType.DISCOVERY,
                    name="Flight Discovery & Feasibility Audit",
                    objective="Search flights and select a flight satisfying all constraints.",
                    allowed_tools=["search_flights", "get_flight_details"],
                    max_react_steps=self.stage_step_limit,
                ),
                HybridStage(
                    stage_id=2,
                    stage_type=StageType.RESERVATION,
                    name="Seat Reservation & Fare Hold",
                    objective="Hold seat on selected compliant flight and acquire booking code.",
                    allowed_tools=["book_seat"],
                    max_react_steps=self.stage_step_limit,
                ),
                HybridStage(
                    stage_id=3,
                    stage_type=StageType.SETTLEMENT,
                    name="Payment & Transaction Settlement",
                    objective="Execute monetary payment for the held reservation code.",
                    allowed_tools=["pay_booking"],
                    max_react_steps=self.stage_step_limit,
                ),
                HybridStage(
                    stage_id=4,
                    stage_type=StageType.VERIFICATION,
                    name="System Ledger Verification & Ticketing",
                    objective="Retrieve booking status and verify confirmation in system ledger.",
                    allowed_tools=["get_booking_status"],
                    max_react_steps=self.stage_step_limit,
                ),
            ],
        )

    @staticmethod
    def _upsert_discovered_flight(
        stage_context: HybridStageContext,
        flight_dict: dict[str, Any],
    ) -> None:
        """Validates and upserts a Flight record into stage_context.discovered_flights."""
        try:
            flight_obj = Flight.model_validate(flight_dict)
        except Exception:  # noqa: BLE001
            return
        for idx, existing in enumerate(stage_context.discovered_flights):
            if existing.flight_number.upper() == flight_obj.flight_number.upper():
                stage_context.discovered_flights[idx] = flight_obj
                return
        stage_context.discovered_flights.append(flight_obj)

    def _execute_micro_react_stage(
        self,
        stage: HybridStage,
        constraints: FlightConstraints,
        stage_context: HybridStageContext,
        user_goal: str,
    ) -> tuple[bool, str | None, int, int, int]:
        """Execute a bounded ReAct loop scoped to an individual milestone stage.

        Args:
            stage: Active HybridStage to execute.
            constraints: Hard constraints data model.
            stage_context: Typed state accumulated across stages.
            user_goal: Natural-language user goal string.

        Returns:
            Tuple of (is_stage_success, failure_reason, model_calls, tool_calls, denied_calls).

        """
        stage.status = StageStatus.ACTIVE
        self.trace(
            "stage_transition",
            stage=stage.stage_id,
            details={
                "phase": "entered",
                "stage_type": stage.stage_type,
                "allowed_tools": stage.allowed_tools,
                "objective": stage.objective,
            },
        )
        stage_tools = {
            name: tool
            for name, tool in self.tools.items()
            if name in stage.allowed_tools
        }

        stage_prompt = (
            f"You are executing Stage {stage.stage_id}: '{stage.name}'.\n"
            f"Stage Objective: {stage.objective}\n"
            f"Allowed Tools for this stage: {stage.allowed_tools}\n"
            f"Global User Constraints: {user_goal}\n"
            f"Accumulated Context from prior stages: {stage_context.model_dump()}\n"
            "Only invoke tools permitted for this stage. "
            "When the stage objective is achieved, "
            "provide your final concise confirmation."
        )

        messages: list[BaseMessage] = [
            SystemMessage(content=stage_prompt),
            HumanMessage(content=f"Proceed with Stage {stage.stage_id} execution."),
        ]

        model_calls = 0
        tool_calls = 0
        denied_calls = 0
        last_denial_reason = ""
        loop_detected = False

        bound_model = (
            self.model.bind_tools(list(stage_tools.values()))
            if hasattr(self.model, "bind_tools")
            else self.model
        )

        for step in range(1, stage.max_react_steps + 1):
            model_calls += 1
            self.trace(
                "model_invoked",
                stage=stage.stage_id,
                details={"step": step},
            )
            response: AIMessage = bound_model.invoke(messages)
            messages.append(response)

            emitted_calls = getattr(response, "tool_calls", None) or []
            self.trace(
                "model_response",
                stage=stage.stage_id,
                details={
                    "step": step,
                    "content": response.content,
                    "tool_calls": emitted_calls,
                },
            )
            if not emitted_calls:
                # Stage ReAct loop concluded with text output
                last_text = (
                    response.content if isinstance(response.content, str) else ""
                )
                stage.stage_output = last_text
                break

            for call in emitted_calls:
                tool_calls += 1
                t_name = call.get("name", "")
                raw_args = call.get("args", {})
                call_id = call.get("id", f"call_stage_{stage.stage_id}_{tool_calls}")

                # Check if placeholder is needed from previous stages
                if "$booking_code" in str(raw_args) and stage_context.booking_code:
                    raw_args = {
                        k: (
                            stage_context.booking_code if v == "$booking_code" else v
                        )
                        for k, v in raw_args.items()
                    }

                if self.audit.is_looping(t_name, raw_args, threshold=3):
                    loop_detected = True
                    denied_calls += 1
                    err_msg = (
                        f"Infinite loop detected: tool '{t_name}' already invoked 3 times "
                        f"with identical arguments: {raw_args}."
                    )
                    last_denial_reason = err_msg
                    self.audit.log(
                        tool_name=t_name,
                        arguments=raw_args,
                        permitted=False,
                        denial_reason=err_msg,
                        execution_result=None,
                    )
                    self.trace(
                        "tool_denied",
                        stage=stage.stage_id,
                        details={
                            "tool": t_name,
                            "arguments": raw_args,
                            "reason": err_msg,
                            "source": "loop_detector",
                        },
                    )
                    messages.append(
                        ToolMessage(
                            content=json.dumps({"status": "denied", "error": err_msg}),
                            tool_call_id=call_id,
                        ),
                    )
                    break

                # reject disallowed tools in current stage
                if t_name not in stage.allowed_tools:
                    denied_calls += 1
                    err_msg = (
                        f"Blocked: Tool '{t_name}' is not allowed in Stage {stage.stage_id} "
                        f"('{stage.name}'). Permitted tools: {stage.allowed_tools}."
                    )
                    last_denial_reason = err_msg
                    self.audit.log(
                        tool_name=t_name,
                        arguments=raw_args,
                        permitted=False,
                        denial_reason=err_msg,
                        execution_result=None,
                    )
                    self.trace(
                        "tool_denied",
                        stage=stage.stage_id,
                        details={
                            "tool": t_name,
                            "arguments": raw_args,
                            "reason": err_msg,
                            "source": "stage_scope",
                        },
                    )
                    messages.append(
                        ToolMessage(
                            content=json.dumps({"status": "denied", "error": err_msg}),
                            tool_call_id=call_id,
                        ),
                    )
                    continue

                # constraint check
                denial_reason = self.check_permission(
                    tool_name=t_name,
                    arguments=raw_args,
                    constraints=constraints,
                )

                if denial_reason:
                    denied_calls += 1
                    last_denial_reason = denial_reason
                    self.audit.log(
                        tool_name=t_name,
                        arguments=raw_args,
                        permitted=False,
                        denial_reason=denial_reason,
                        execution_result=None,
                    )
                    self.trace(
                        "tool_denied",
                        stage=stage.stage_id,
                        details={
                            "tool": t_name,
                            "arguments": raw_args,
                            "reason": denial_reason,
                            "source": "permission_policy",
                        },
                    )
                    messages.append(
                        ToolMessage(
                            content=json.dumps(
                                {"status": "denied", "error": denial_reason},
                            ),
                            tool_call_id=call_id,
                        ),
                    )
                    continue

                # execute permitted tool
                target_tool = stage_tools.get(t_name)
                self.trace(
                    "tool_started",
                    stage=stage.stage_id,
                    details={"tool": t_name, "arguments": raw_args},
                )
                try:
                    tool_res: dict[str, Any] = (
                        target_tool.invoke(raw_args)
                        if target_tool
                        else {"status": "error", "error": f"Tool '{t_name}' missing."}
                    )
                except Exception as exc:  # noqa: BLE001
                    tool_res = {"status": "error", "error": str(exc)}

                if self.audit.is_empty_result(tool_res):
                    tool_res = {
                        "status": "error",
                        "error": f"Tool '{t_name}' returned empty or corrupt result.",
                    }

                self.audit.log(
                    tool_name=t_name,
                    arguments=raw_args,
                    permitted=True,
                    denial_reason=None,
                    execution_result=tool_res,
                )
                self.trace(
                    "tool_completed",
                    stage=stage.stage_id,
                    details={
                        "tool": t_name,
                        "arguments": raw_args,
                        "result": tool_res,
                    },
                )
                messages.append(
                    ToolMessage(
                        content=json.dumps(tool_res)
                        if not isinstance(tool_res, str)
                        else tool_res,
                        tool_call_id=call_id,
                    ),
                )

                # update stage context with full typed entities
                if isinstance(tool_res, dict):
                    if "booking_code" in tool_res and isinstance(
                        tool_res["booking_code"], str
                    ):
                        stage_context.booking_code = tool_res["booking_code"]
                    if "amount_vnd" in tool_res and isinstance(
                        tool_res["amount_vnd"], int
                    ):
                        stage_context.amount_vnd = tool_res["amount_vnd"]
                    if "flights" in tool_res and isinstance(tool_res["flights"], list):
                        for f_item in tool_res["flights"]:
                            if isinstance(f_item, dict):
                                self._upsert_discovered_flight(stage_context, f_item)
                    if "flight" in tool_res and isinstance(tool_res["flight"], dict):
                        self._upsert_discovered_flight(stage_context, tool_res["flight"])
                    if tool_res.get("status") in ("error", "not_found"):
                        last_denial_reason = str(tool_res.get("error"))
                        continue

            if loop_detected:
                stage.status = StageStatus.FAILED
                return (
                    False,
                    last_denial_reason,
                    model_calls,
                    tool_calls,
                    denied_calls,
                )

        # verify stage post-conditions
        if stage.stage_type == StageType.RESERVATION and not stage_context.booking_code:
            stage.status = StageStatus.FAILED
            return (
                False,
                last_denial_reason
                or "Stage 2 failed: no seat hold was successfully completed.",
                model_calls,
                tool_calls,
                denied_calls,
            )

        if stage.stage_type == StageType.SETTLEMENT:
            raw_db: FlightDatabaseProtocol = getattr(self.db, "raw_db", self.db)
            b_code = stage_context.booking_code
            b_rec = raw_db.get_booking(b_code) if b_code else None
            if not b_rec or not b_rec.is_paid:
                stage.status = StageStatus.FAILED
                return (
                    False,
                    last_denial_reason
                    or "Stage 3 failed: payment not verified in system ledger.",
                    model_calls,
                    tool_calls,
                    denied_calls,
                )

        stage.status = StageStatus.COMPLETED
        return True, None, model_calls, tool_calls, denied_calls

    def run(
        self,
        constraints: FlightConstraints,
        raw_prompt: str | None = None,
    ) -> HarnessResult:
        """Execute the macro-plan of stages. Each stage run a bounded micro-ReAct loop.

        Args:
            constraints: User constraints data model.
            raw_prompt: Optional natural-language prompt override for linguistic evaluation.

        Returns:
            HarnessResult containing aggregate trace, stage outcomes, and ledger
                verification.

        """
        user_goal = (
            raw_prompt if raw_prompt is not None else constraints.to_prompt()
        )
        self.trace(
            "user_submitted",
            details={"goal": user_goal, "constraints": constraints},
        )
        macro_plan = self._build_default_macro_plan(constraints, user_goal=user_goal)
        stage_context = HybridStageContext()

        total_model_calls = 0
        total_tool_calls = 0
        denied_tool_calls = 0
        failure_stage: HybridStage | None = None
        failure_reason = ""

        # execute stages sequentially
        for stage in macro_plan.stages:
            success, reason, m_calls, t_calls, d_calls = (
                self._execute_micro_react_stage(
                    stage=stage,
                    constraints=constraints,
                    stage_context=stage_context,
                    user_goal=user_goal,
                )
            )
            total_model_calls += m_calls
            total_tool_calls += t_calls
            denied_tool_calls += d_calls
            self.trace(
                "stage_transition",
                stage=stage.stage_id,
                details={
                    "phase": "exited",
                    "status": stage.status,
                    "success": success,
                    "reason": reason,
                },
            )

            if not success:
                failure_stage = stage
                failure_reason = (
                    reason
                    or f"Stage {stage.stage_id} did not satisfy acceptance criteria."
                )
                break

        # verification against system database
        is_done, confirmed_booking = self.verify_completion(constraints)
        self.trace(
            "verifier_checked",
            details={"is_done": is_done, "booking": confirmed_booking},
        )

        if is_done and confirmed_booking and failure_stage is None:
            self.trace(
                "run_completed",
                details={"status": "SUCCESS", "model_calls": total_model_calls},
            )
            return HarnessResult(
                status=HarnessStatus.SUCCESS,
                is_done=True,
                harness_design="Hybrid",
                total_model_calls=total_model_calls,
                total_tool_calls=total_tool_calls,
                denied_tool_calls=denied_tool_calls,
                final_booking=confirmed_booking,
                audit_trail=self.audit.records,
                handoff=None,
                summary=(
                    f"Hybrid harness successfully executed all 4 macro stages. "
                    f"Flight {confirmed_booking.flight_number} booked and paid "
                    f"(Reservation: {confirmed_booking.booking_code}, Amount: {confirmed_booking.amount_vnd:,} VND)."
                ),
            )

        stage_id_info = (
            f"Stage {failure_stage.stage_id} ('{failure_stage.name}')"
            if failure_stage
            else "Post-verification"
        )
        handoff_report = self.create_handoff(
            reason=f"Hybrid execution blocked at {stage_id_info}. Cause: {failure_reason or 'No verified booking in ledger.'}",
            constraints=constraints,
        )

        self.trace(
            "run_completed",
            details={
                "status": "HANDOFF",
                "reason": failure_reason or "verification_failed",
                "stage": failure_stage.stage_id if failure_stage else None,
            },
        )
        return HarnessResult(
            status=HarnessStatus.HANDOFF,
            is_done=False,
            harness_design="Hybrid",
            total_model_calls=total_model_calls,
            total_tool_calls=total_tool_calls,
            denied_tool_calls=denied_tool_calls,
            final_booking=None,
            audit_trail=self.audit.records,
            handoff=handoff_report,
            summary=(
                f"Hybrid harness escalated to human review at {stage_id_info}. "
                f"Cause: {failure_reason or 'State verification failed in ledger.'}"
            ),
        )

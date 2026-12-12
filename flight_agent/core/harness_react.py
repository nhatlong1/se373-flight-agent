"""ReAct (Reasoning and Acting) Flight Agent Harness.

This module implements the ReAct harness architecture. In this design, the model
interleaves reasoning and tool invocations step-by-step. The harness intercepts
each tool invocation before execution, evaluating permissions against structured
constraint data, monitoring iteration budgets, detecting infinite loops, and
performing ground-truth verification on the system ledger upon termination.
"""

import json
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.tools import BaseTool

from flight_agent.harness.base_harness import BaseFlightHarness
from flight_agent.harness.jsonl_tracer import JSONLTracer
from flight_agent.harness.permission import (
    FlightDatabaseProtocol,
    PermissionPolicyProtocol,
)
from flight_agent.models.audit import HarnessResult, HarnessStatus
from flight_agent.models.constraints import FlightConstraints
from flight_agent.tools.flight_tools import FlightToolKit


class ReActFlightHarness(BaseFlightHarness):
    """ReAct execution harness enforcing step-by-step guardrails and audit tracing.

    Attributes:
        model: Language model or scripted agent driving step decisions.
        max_iterations: Maximum model invocation budget for the session.
        system_prompt: Guiding prompt explaining agent persona and available tools.
    """

    def __init__(
        self,
        model: BaseChatModel,
        db: FlightDatabaseProtocol | None = None,
        permission_policy: PermissionPolicyProtocol | None = None,
        max_iterations: int = 10,
        system_prompt: str | None = None,
        tracer: JSONLTracer | None = None,
    ) -> None:
        """Initializes the ReAct harness with model, database, permission policy, and iteration limit.

        Args:
            model: Chat model instance supporting tool calling.
            db: Optional FlightDatabaseProtocol instance.
            permission_policy: Optional PermissionPolicyProtocol instance.
            max_iterations: Maximum model reasoning steps permitted.
            system_prompt: Optional custom system instructions.
            tracer: Optional JSONLTracer recording structured execution events.
        """
        super().__init__(db=db, permission_policy=permission_policy, tracer=tracer)
        self.model: BaseChatModel = model
        self.max_iterations: int = max_iterations
        self.toolkit: FlightToolKit = FlightToolKit(self.db)
        self.tools: dict[str, BaseTool] = {t.name: t for t in self.toolkit.get_tools()}

        self.system_prompt: str = (
            system_prompt
            or "You are an autonomous flight booking agent. Your task is to find and book a "
            "flight that satisfies ALL user constraints. Use the provided tools in sequence: "
            "search_flights, book_seat, pay_booking, and get_booking_status. "
            "If no available flight satisfies the constraints, do not attempt to book. "
            "Stop and explain the limitation."
        )

    def run(
        self,
        constraints: FlightConstraints,
        raw_prompt: str | None = None,
    ) -> HarnessResult:
        """Executes the ReAct loop until task completion, constraint denial, or budget exhaustion.

        Args:
            constraints: User booking requirements stored as structured data.
            raw_prompt: Optional natural-language prompt override for linguistic evaluation.

        Returns:
            Comprehensive HarnessResult detailing final verification status and audit trace.
        """
        user_prompt = (
            raw_prompt if raw_prompt is not None else constraints.to_prompt()
        )
        messages: list[BaseMessage] = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=user_prompt),
        ]
        self.trace(
            "user_submitted",
            details={"goal": user_prompt, "constraints": constraints},
        )

        total_model_calls = 0
        total_tool_calls = 0
        denied_tool_calls = 0
        loop_detected = False
        termination_reason = "Normal completion"

        # Bind tools to the model if the model supports tool binding
        bound_model = (
            self.model.bind_tools(list(self.tools.values()))
            if hasattr(self.model, "bind_tools")
            else self.model
        )

        for iteration in range(1, self.max_iterations + 1):
            total_model_calls += 1
            self.trace("model_invoked", details={"iteration": iteration})
            ai_response: AIMessage = bound_model.invoke(messages)
            messages.append(ai_response)

            # Check if model emitted any tool calls
            tool_calls = getattr(ai_response, "tool_calls", None) or []
            self.trace(
                "model_response",
                details={
                    "iteration": iteration,
                    "content": ai_response.content,
                    "tool_calls": tool_calls,
                },
            )
            if not tool_calls:
                # Model provided a direct textual answer without further tool requests
                termination_reason = "Model concluded conversation"
                break

            for call in tool_calls:
                total_tool_calls += 1
                tool_name: str = call.get("name", "")
                raw_args: dict[str, Any] = call.get("args", {})
                call_id: str = call.get("id", f"call_{total_tool_calls}")

                # Anomaly / Loop Detection when the same call already occurred >= 3 times
                if self.audit.is_looping(tool_name, raw_args, threshold=3):
                    loop_detected = True
                    denial_reason = (
                        f"Infinite loop detected: tool '{tool_name}' already invoked 3 times "
                        f"with identical arguments: {raw_args}."
                    )
                    self.audit.log(
                        tool_name=tool_name,
                        arguments=raw_args,
                        permitted=False,
                        denial_reason=denial_reason,
                        execution_result=None,
                    )
                    self.trace(
                        "tool_denied",
                        details={
                            "tool": tool_name,
                            "arguments": raw_args,
                            "reason": denial_reason,
                            "source": "loop_detector",
                        },
                    )
                    denied_tool_calls += 1
                    termination_reason = denial_reason
                    messages.append(
                        ToolMessage(
                            content=json.dumps(
                                {"status": "denied", "error": denial_reason}
                            ),
                            tool_call_id=call_id,
                        )
                    )
                    break

                denial_reason = self.check_permission(
                    tool_name=tool_name,
                    arguments=raw_args,
                    constraints=constraints,
                )

                if denial_reason:
                    denied_tool_calls += 1
                    blocked_result = {
                        "status": "denied",
                        "error": denial_reason,
                        "constraint_prompt": constraints.to_prompt(),
                    }
                    self.audit.log(
                        tool_name=tool_name,
                        arguments=raw_args,
                        permitted=False,
                        denial_reason=denial_reason,
                        execution_result=None,
                    )
                    self.trace(
                        "tool_denied",
                        details={
                            "tool": tool_name,
                            "arguments": raw_args,
                            "reason": denial_reason,
                            "source": "permission_policy",
                        },
                    )
                    messages.append(
                        ToolMessage(
                            content=json.dumps(blocked_result),
                            tool_call_id=call_id,
                        )
                    )
                else:
                    target_tool = self.tools.get(tool_name)
                    self.trace(
                        "tool_started",
                        details={"tool": tool_name, "arguments": raw_args},
                    )
                    if target_tool is None:
                        tool_output = {
                            "status": "error",
                            "error": f"Tool '{tool_name}' not registered in harness.",
                        }
                    else:
                        try:
                            tool_output = target_tool.invoke(raw_args)
                        except Exception as exc:  # noqa: BLE001
                            tool_output = {"status": "error", "error": str(exc)}

                    if self.audit.is_empty_result(tool_output):
                        tool_output = {
                            "status": "error",
                            "error": f"Tool '{tool_name}' returned empty or corrupt result. Tool failure.",
                        }

                    self.audit.log(
                        tool_name=tool_name,
                        arguments=raw_args,
                        permitted=True,
                        denial_reason=None,
                        execution_result=tool_output,
                    )
                    self.trace(
                        "tool_completed",
                        details={
                            "tool": tool_name,
                            "arguments": raw_args,
                            "result": tool_output,
                        },
                    )
                    messages.append(
                        ToolMessage(
                            content=json.dumps(tool_output)
                            if not isinstance(tool_output, str)
                            else tool_output,
                            tool_call_id=call_id,
                        )
                    )

            if loop_detected:
                break
        else:
            termination_reason = (
                f"Exceeded maximum model iteration budget ({self.max_iterations} steps)"
            )

        last_ai_message = next(
            (m for m in reversed(messages) if isinstance(m, AIMessage)), None
        )
        final_answer = (
            last_ai_message.content
            if last_ai_message and isinstance(last_ai_message.content, str)
            else ""
        )
        fake_facts = self.audit.ungrounded_facts(
            final_answer,
            prompt_context=f"{user_prompt} {constraints.to_prompt()}",
        )
        if fake_facts:
            termination_reason = f"Tool hallucination detected: facts {fake_facts} do not come from any tool result."

        is_done, confirmed_booking = self.verify_completion(constraints)
        self.trace(
            "verifier_checked",
            details={"is_done": is_done, "booking": confirmed_booking},
        )

        if is_done and confirmed_booking:
            self.trace(
                "run_completed",
                details={"status": "SUCCESS", "model_calls": total_model_calls},
            )
            return HarnessResult(
                status=HarnessStatus.SUCCESS,
                is_done=True,
                harness_design="ReAct",
                total_model_calls=total_model_calls,
                total_tool_calls=total_tool_calls,
                denied_tool_calls=denied_tool_calls,
                final_booking=confirmed_booking,
                audit_trail=self.audit.records,
                handoff=None,
                summary=(
                    f"ReAct agent successfully booked flight {confirmed_booking.flight_number} "
                    f"(Reservation: {confirmed_booking.booking_code}, Amount: {confirmed_booking.amount_vnd:,} VND). "
                    f"Verified by harness ledger inspection."
                ),
            )

        handoff_report = self.create_handoff(
            reason=f"Goal not verified. Termination cause: {termination_reason}.",
            constraints=constraints,
        )

        self.trace(
            "run_completed",
            details={
                "status": "HANDOFF",
                "model_calls": total_model_calls,
                "reason": termination_reason,
            },
        )
        return HarnessResult(
            status=HarnessStatus.HANDOFF,
            is_done=False,
            harness_design="ReAct",
            total_model_calls=total_model_calls,
            total_tool_calls=total_tool_calls,
            denied_tool_calls=denied_tool_calls,
            final_booking=None,
            audit_trail=self.audit.records,
            handoff=handoff_report,
            summary=(
                f"ReAct harness halted without a verified booking. Reason: {termination_reason}. "
                f"Generated structured handoff report for human reviewer."
            ),
        )

"""Plan-then-Execute Flight Agent Harness.

This module implements the Plan-then-Execute harness architecture. In this design,
the model is invoked once during a planning phase to synthesize a global execution
plan (represented by PlanSchema). The harness validates and executes this plan
deterministically in plain Python code without interleaved model calls, enforcing
permissions before each step and verifying ground-truth ledger state upon completion.
"""

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate

from flight_agent.harness.base_harness import BaseFlightHarness
from flight_agent.harness.jsonl_tracer import JSONLTracer
from flight_agent.harness.permission import (
    FlightDatabaseProtocol,
    PermissionPolicyProtocol,
)
from flight_agent.models.audit import HarnessResult, HarnessStatus
from flight_agent.models.constraints import FlightConstraints
from flight_agent.models.plan import PlanSchema
from flight_agent.tools.flight_tools import FlightToolKit

if TYPE_CHECKING:
    from langchain_core.tools import BaseTool


class PlanThenExecuteFlightHarness(BaseFlightHarness):
    """Plan-then-Execute harness decoupling global planning from deterministic execution.

    Attributes:
        model: Language model providing structured plan formulation.
        max_plan_attempts: Maximum attempts to solicit an approved plan from the model.
        human_review_hook: Optional callable invoked to approve or reject proposed plans.

    """

    def __init__(
        self,
        model: BaseChatModel,
        db: FlightDatabaseProtocol | None = None,
        permission_policy: PermissionPolicyProtocol | None = None,
        max_plan_attempts: int = 2,
        human_review_hook: Callable[[PlanSchema], bool] | None = None,
        tracer: JSONLTracer | None = None,
    ) -> None:
        """Initialize the Plan-then-Execute harness.

        Args:
            model: Chat model instance supporting structured output.
            db: Optional FlightDatabaseProtocol instance.
            permission_policy: Optional PermissionPolicyProtocol instance.
            max_plan_attempts: Number of planning iterations allowed if a plan is rejected.
            human_review_hook: Optional callback taking a PlanSchema and returning bool.
            tracer: Optional JSONLTracer recording structured execution events.

        """
        super().__init__(db=db, permission_policy=permission_policy, tracer=tracer)
        self.model: BaseChatModel = model
        self.max_plan_attempts: int = max_plan_attempts
        self.human_review_hook: Callable[[PlanSchema], bool] | None = human_review_hook
        self.toolkit: FlightToolKit = FlightToolKit(self.db)
        self.tools: dict[str, BaseTool] = {t.name: t for t in self.toolkit.get_tools()}

        self.planner_prompt: ChatPromptTemplate = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    (
                        "You are a flight booking planner. Analyze the goal "
                        "and available flights, then formulate a complete "
                        "sequential plan using the available tools:\n"
                        "- book_seat(flight_number: str, passenger_name: str, passenger_email: str, seat_preference: str = 'window')\n"
                        "- pay_booking(booking_code: str, amount_vnd: int)\n"
                        "- get_booking_status(booking_code: str)\n"
                        'Use "$booking_code" as a placeholder in parameters '
                        "for the booking reservation code that will be returned "
                        "dynamically by book_seat. CRITICAL: If NO flight with "
                        "available_seats > 0 meets ALL user constraints, return "
                        "an empty plan with zero steps and explain why in contingency_note.\n"
                        "STRICT OUTPUT CONTRACT: your response is consumed directly by an "
                        "automated parser. Emit exactly one raw JSON object and nothing else. "
                        "Do not emit markdown code fences, conversational preambles, "
                        "explanations before or after the JSON, or reasoning blocks. "
                        "Required JSON fields: goal_summary (string), steps (array of objects "
                        "with step_id (integer, starting at 1 and sequential), tool_name "
                        "(string, one of book_seat, pay_booking, get_booking_status), "
                        "arguments (object of tool parameters), and purpose (string)), "
                        "and contingency_note (string or null). Use only the listed tools."
                    ),
                ),
                (
                    "human",
                    (
                        "Goal: {goal}\n"
                        "Available flights from initial search:\n{flights_json}"
                    ),
                ),
            ]
        )

    def _resolve_placeholders(
        self,
        arguments: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Substitutes dynamic runtime variables (e.g. '$booking_code') into arguments.

        Args:
            arguments: Dictionary of raw step parameters.
            context: Dictionary of runtime variables generated by earlier steps.

        Returns:
            Resolved arguments dictionary.

        """
        resolved: dict[str, Any] = {}
        for key, val in arguments.items():
            if isinstance(val, str) and val in ("$booking_code", "$code"):
                resolved[key] = (
                    context.get("booking_code") or context.get("code") or val
                )
            elif isinstance(val, str) and val.startswith("$"):
                var_name = val[1:]
                resolved[key] = context.get(var_name, val)
            else:
                resolved[key] = val
        return resolved

    def _invoke_planner(
        self,
        goal_text: str,
        flights_payload: list[dict[str, Any]],
        feedback: str | None = None,
    ) -> Any:
        """Invokes structured output planner with fallback to function_calling mode.

        Args:
            goal_text: User goal or persona prompt.
            flights_payload: Candidate flights returned by reconnaissance.
            feedback: Optional validation error feedback from a previous rejected attempt.

        Returns:
            Raw structured planner output.
        """
        goal_with_feedback = goal_text
        if feedback:
            goal_with_feedback = (
                f"{goal_text}\n\n"
                f"CORRECTION REQUIRED: your previous plan was rejected. {feedback}\n"
                "Re-emit a complete, schema-compliant plan. Do not repeat the invalid output."
            )
        payload = {
            "goal": goal_with_feedback,
            "flights_json": str(flights_payload),
        }
        try:
            chain = self.planner_prompt | self.model.with_structured_output(PlanSchema)
            return chain.invoke(payload)
        except Exception:
            chain_fc = self.planner_prompt | self.model.with_structured_output(
                PlanSchema, method="function_calling"
            )
            return chain_fc.invoke(payload)

    @staticmethod
    def _extract_json_object(text: str) -> dict[str, Any] | None:
        """Extracts the first JSON object from a raw model response.

        Tolerates markdown code fences and conversational preambles emitted by
        models that lack provider-level JSON schema enforcement.

        Args:
            text: Raw model response.

        Returns:
            Parsed JSON object, or None when no valid object is present.
        """
        import json as _json

        stripped = text.strip()
        candidates = [stripped]
        if "```" in stripped:
            for chunk in stripped.split("```"):
                chunk = chunk.strip()
                if chunk.startswith("json"):
                    chunk = chunk[4:].strip()
                candidates.append(chunk)
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start != -1 and end > start:
            candidates.append(stripped[start : end + 1])
        for candidate in candidates:
            try:
                parsed = _json.loads(candidate)
            except (ValueError, TypeError):
                continue
            if isinstance(parsed, dict):
                return parsed
        return None

    def _coerce_plan(self, raw_plan: Any) -> PlanSchema:
        """Coerces raw planner output into a validated PlanSchema.

        Args:
            raw_plan: Structured output object, dictionary, or raw text.

        Returns:
            Validated PlanSchema.

        Raises:
            ValueError: When the raw output cannot be interpreted as a plan.
        """
        if isinstance(raw_plan, PlanSchema):
            return raw_plan
        if isinstance(raw_plan, dict):
            return PlanSchema.model_validate(raw_plan)
        if isinstance(raw_plan, str):
            parsed = self._extract_json_object(raw_plan)
            if parsed is not None:
                return PlanSchema.model_validate(parsed)
            raise ValueError(
                "Planner returned plain text without a JSON plan object: "
                f"{raw_plan[:300]}"
            )
        raise ValueError(f"Unsupported planner output type: {type(raw_plan)!r}")

    def run(
        self,
        constraints: FlightConstraints,
        raw_prompt: str | None = None,
    ) -> HarnessResult:
        """Execute the Plan-then-Execute lifecycle against the specified constraints.

        Args:
            constraints: User constraints data model.
            raw_prompt: Optional natural-language prompt override for linguistic evaluation.

        Returns:
            HarnessResult containing outcome, execution trace, and verification status.

        """
        total_model_calls = 0
        total_tool_calls = 0
        denied_tool_calls = 0
        user_prompt = (
            raw_prompt if raw_prompt is not None else constraints.to_prompt()
        )
        self.trace(
            "user_submitted",
            details={"goal": user_prompt, "constraints": constraints},
        )

        # Phase 1: Query candidate flights through the standard permission + tool pipeline
        search_args = {
            "origin": constraints.origin,
            "destination": constraints.destination,
            "date": constraints.date,
        }
        total_tool_calls += 1
        search_denial = self.check_permission(
            tool_name="search_flights",
            arguments=search_args,
            constraints=constraints,
        )
        if search_denial:
            denied_tool_calls += 1
            self.audit.log(
                tool_name="search_flights",
                arguments=search_args,
                permitted=False,
                denial_reason=search_denial,
                execution_result=None,
            )
            self.trace(
                "tool_denied",
                details={
                    "tool": "search_flights",
                    "arguments": search_args,
                    "reason": search_denial,
                },
            )
            handoff_report = self.create_handoff(
                reason=f"Initial flight search denied: {search_denial}",
                constraints=constraints,
            )
            self.trace(
                "run_completed",
                details={"status": "HANDOFF", "reason": "initial_search_denied"},
            )
            return HarnessResult(
                status=HarnessStatus.HANDOFF,
                is_done=False,
                harness_design="Plan-then-Execute",
                total_model_calls=total_model_calls,
                total_tool_calls=total_tool_calls,
                denied_tool_calls=denied_tool_calls,
                final_booking=None,
                audit_trail=self.audit.records,
                handoff=handoff_report,
                summary=f"Plan-then-Execute harness halted during initial search: {search_denial}",
            )

        search_tool = self.tools["search_flights"]
        self.trace(
            "tool_started",
            details={"tool": "search_flights", "arguments": search_args},
        )
        try:
            search_res = search_tool.invoke(search_args)
        except Exception as exc:  # noqa: BLE001
            search_res = {"status": "error", "error": str(exc)}

        if self.audit.is_empty_result(search_res):
            search_res = {
                "status": "error",
                "error": "Tool 'search_flights' returned empty or corrupt result.",
            }

        self.audit.log(
            tool_name="search_flights",
            arguments=search_args,
            permitted=True,
            denial_reason=None,
            execution_result=search_res,
        )
        self.trace(
            "tool_completed",
            details={
                "tool": "search_flights",
                "arguments": search_args,
                "result": search_res,
            },
        )

        if search_res.get("status") != "ok":
            handoff_report = self.create_handoff(
                reason=f"Initial flight search failed: {search_res.get('error')}",
                constraints=constraints,
            )
            self.trace(
                "run_completed",
                details={"status": "HANDOFF", "reason": "initial_search_failed"},
            )
            return HarnessResult(
                status=HarnessStatus.HANDOFF,
                is_done=False,
                harness_design="Plan-then-Execute",
                total_model_calls=total_model_calls,
                total_tool_calls=total_tool_calls,
                denied_tool_calls=denied_tool_calls,
                final_booking=None,
                audit_trail=self.audit.records,
                handoff=handoff_report,
                summary=f"Plan-then-Execute harness halted due to initial search failure: {search_res.get('error')}",
            )

        flights_payload: list[dict[str, Any]] = search_res.get("flights", [])

        # Phase 2: Plan synthesis
        approved_plan: PlanSchema | None = None
        synthesis_failure_reason = ""
        feedback: str | None = None
        for attempt in range(1, self.max_plan_attempts + 1):
            total_model_calls += 1
            self.trace(
                "model_invoked",
                details={"attempt": attempt, "phase": "plan_synthesis"},
            )
            try:
                raw_plan = self._invoke_planner(
                    user_prompt, flights_payload, feedback=feedback
                )
                self.trace(
                    "model_response",
                    details={"attempt": attempt, "raw": raw_plan},
                )
                plan_draft: PlanSchema = self._coerce_plan(raw_plan)
            except Exception as exc:  # noqa: BLE001
                feedback = f"{type(exc).__name__}: {exc}"
                self.trace(
                    "plan_rejected",
                    details={"attempt": attempt, "error": feedback},
                )
                if attempt >= self.max_plan_attempts:
                    synthesis_failure_reason = (
                        f"Plan synthesis failed after {attempt} attempt(s): {exc}"
                    )
                    approved_plan = None
                    break
                continue

            if plan_draft.is_empty:
                # The model verified that no flight meets constraints
                approved_plan = plan_draft
                self.trace(
                    "plan_synthesized",
                    details={"attempt": attempt, "plan": plan_draft},
                )
                break

            # Human or automated review gate
            if self.human_review_hook is not None:
                is_approved = self.human_review_hook(plan_draft)
                if is_approved:
                    approved_plan = plan_draft
                    self.trace(
                        "plan_synthesized",
                        details={"attempt": attempt, "plan": plan_draft},
                    )
                    break
                feedback = "The plan was rejected by the review gate."
            else:
                approved_plan = plan_draft
                self.trace(
                    "plan_synthesized",
                    details={"attempt": attempt, "plan": plan_draft},
                )
                break

        # Check if plan is missing or empty
        if approved_plan is None or approved_plan.is_empty:
            reason_msg = (
                synthesis_failure_reason
                or "Planner returned empty plan: no flights satisfy hard constraints."
            )
            handoff_report = self.create_handoff(
                reason=reason_msg,
                constraints=constraints,
            )
            self.trace(
                "run_completed",
                details={"status": "HANDOFF", "reason": "empty_plan"},
            )
            return HarnessResult(
                status=HarnessStatus.HANDOFF,
                is_done=False,
                harness_design="Plan-then-Execute",
                total_model_calls=total_model_calls,
                total_tool_calls=total_tool_calls,
                denied_tool_calls=denied_tool_calls,
                final_booking=None,
                audit_trail=self.audit.records,
                handoff=handoff_report,
                summary="Plan-then-Execute harness generated an empty plan as no flight satisfies constraints.",
            )

        # Phase 3: Plan execution
        runtime_context: dict[str, Any] = {}
        execution_failed = False
        failure_reason = ""

        for step in approved_plan.steps:
            total_tool_calls += 1
            tool_name = step.tool_name
            resolved_args = self._resolve_placeholders(step.arguments, runtime_context)
            self.trace(
                "tool_started",
                details={
                    "tool": tool_name,
                    "arguments": resolved_args,
                    "step_id": step.step_id,
                },
            )

            denial_reason = self.check_permission(
                tool_name=tool_name,
                arguments=resolved_args,
                constraints=constraints,
            )

            if denial_reason:
                denied_tool_calls += 1
                execution_failed = True
                failure_reason = f"Step {step.step_id} ({tool_name}) denied by harness: {denial_reason}"
                self.audit.log(
                    tool_name=tool_name,
                    arguments=resolved_args,
                    permitted=False,
                    denial_reason=denial_reason,
                    execution_result=None,
                )
                self.trace(
                    "tool_denied",
                    details={
                        "tool": tool_name,
                        "arguments": resolved_args,
                        "reason": denial_reason,
                        "source": "permission_policy",
                    },
                )
                break

            target_tool = self.tools.get(tool_name)
            if target_tool is None:
                denied_tool_calls += 1
                execution_failed = True
                failure_reason = f"Tool '{tool_name}' not registered in harness."
                self.audit.log(
                    tool_name=tool_name,
                    arguments=resolved_args,
                    permitted=False,
                    denial_reason=failure_reason,
                    execution_result=None,
                )
                self.trace(
                    "tool_denied",
                    details={
                        "tool": tool_name,
                        "arguments": resolved_args,
                        "reason": failure_reason,
                        "source": "unregistered_tool",
                    },
                )
                break

            try:
                result_payload = target_tool.invoke(resolved_args)
            except Exception as exc:  # noqa: BLE001
                execution_failed = True
                failure_reason = f"Tool '{tool_name}' execution exception: {exc}"
                result_payload = {"status": "error", "error": str(exc)}

            if self.audit.is_empty_result(result_payload):
                result_payload = {
                    "status": "error",
                    "error": f"Tool '{tool_name}' returned empty or corrupt result.",
                }

            self.audit.log(
                tool_name=tool_name,
                arguments=resolved_args,
                permitted=True,
                denial_reason=None,
                execution_result=result_payload,
            )
            self.trace(
                "tool_completed",
                details={
                    "tool": tool_name,
                    "arguments": resolved_args,
                    "result": result_payload,
                },
            )

            if isinstance(result_payload, dict):
                # Populate dynamic context for subsequent step placeholders
                if "booking_code" in result_payload:
                    runtime_context["booking_code"] = result_payload["booking_code"]
                if "code" in result_payload:
                    runtime_context["code"] = result_payload["code"]
                if result_payload.get("status") in ("error", "not_found"):
                    execution_failed = True
                    failure_reason = f"Step {step.step_id} ({tool_name}) returned error: {result_payload.get('error')}"
                    break

        # Phase 4: Verification
        is_done, confirmed_booking = self.verify_completion(constraints)
        self.trace(
            "verifier_checked",
            details={"is_done": is_done, "booking": confirmed_booking},
        )

        if is_done and confirmed_booking and not execution_failed:
            self.trace(
                "run_completed",
                details={"status": "SUCCESS", "model_calls": total_model_calls},
            )
            return HarnessResult(
                status=HarnessStatus.SUCCESS,
                is_done=True,
                harness_design="Plan-then-Execute",
                total_model_calls=total_model_calls,
                total_tool_calls=total_tool_calls,
                denied_tool_calls=denied_tool_calls,
                final_booking=confirmed_booking,
                audit_trail=self.audit.records,
                handoff=None,
                summary=(
                    f"Plan-then-Execute harness successfully executed plan for flight {confirmed_booking.flight_number} "
                    f"(Reservation: {confirmed_booking.booking_code}, Amount: {confirmed_booking.amount_vnd:,} VND)."
                ),
            )

        # Plan execution stalled or failed verification -> Escalate
        handoff_report = self.create_handoff(
            reason=f"Plan execution halted. Cause: {failure_reason or 'Verification failed in database.'}",
            constraints=constraints,
        )

        self.trace(
            "run_completed",
            details={
                "status": "HANDOFF",
                "reason": failure_reason or "verification_failed",
            },
        )
        return HarnessResult(
            status=HarnessStatus.HANDOFF,
            is_done=False,
            harness_design="Plan-then-Execute",
            total_model_calls=total_model_calls,
            total_tool_calls=total_tool_calls,
            denied_tool_calls=denied_tool_calls,
            final_booking=None,
            audit_trail=self.audit.records,
            handoff=handoff_report,
            summary=f"Plan-then-Execute harness escalated to human. Cause: {failure_reason or 'State verification failed.'}",
        )

"""Audit trail logging, anomaly detection, loop detection, and hallucination verification.

This module maintains the execution trace for the harness, recording every tool
call attempt, permission decision, and tool return value. It also provides
anomaly detection, including infinite loop detection, state corruption detection,
and hallucination/ungrounded fact extraction matching sample_impls failure modes.
"""

import json
import re
from datetime import datetime
from typing import Any

from flight_agent.models.audit import ToolCallRecord


class AuditLogger:
    """Execution history logger and anomaly detection engine for agent harnesses."""

    def __init__(self) -> None:
        """Initialise an empty audit trail."""
        self._records: list[ToolCallRecord] = []

    @property
    def records(self) -> list[ToolCallRecord]:
        """Provides read-only view of recorded audit entries.

        Returns:
            List of ToolCallRecord items.

        """
        return list(self._records)

    def log(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        permitted: bool,
        denial_reason: str | None = None,
        execution_result: dict[str, Any] | None = None,
    ) -> ToolCallRecord:
        """Append a new intercepted tool interaction to the audit log.

        Args:
            tool_name: Name of the invoked tool.
            arguments: Parameters passed to the tool.
            permitted: True if allowed by permission policy; False if blocked.
            denial_reason: Optional explanation if blocked.
            execution_result: Result payload returned by tool execution.

        Returns:
            The created and stored ToolCallRecord.

        """
        step_idx = len(self._records) + 1
        record = ToolCallRecord(
            step_number=step_idx,
            tool_name=tool_name,
            arguments=arguments,
            permitted=permitted,
            denial_reason=denial_reason,
            execution_result=execution_result,
            timestamp=datetime.now().isoformat(),  # noqa: DTZ005
        )
        self._records.append(record)
        return record

    def is_looping(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        threshold: int = 3,
    ) -> bool:
        """Detect whether the model is trapped in an identical repetitive tool loop.

        Args:
            tool_name: Target tool being invoked.
            arguments: Target argument dictionary.
            threshold: Number of identical consecutive or recent calls triggering loop alarm.

        Returns:
            True if the call has occurred `threshold` or more times in history.

        """
        matches = 0
        for rec in reversed(self._records):
            if rec.tool_name == tool_name and rec.arguments == arguments:
                matches += 1
            else:
                break
        return matches >= threshold

    def is_empty_result(self, result: dict[str, Any] | None) -> bool:
        """Detect whether a tool returned an empty or corrupt state payload.

        Args:
            result: Result dictionary returned by a tool.

        Returns:
            True if result is None, not a dict, empty, or missing 'status'; False otherwise.

        """
        if not result or not isinstance(result, dict):
            return True
        return "status" not in result

    def ungrounded_facts(self, answer: str, prompt_context: str = "") -> list[str]:
        """Identify hallucinated entities (flight numbers, fares) in the model's textual answer.

        Args:
            answer: Textual response produced by the model.
            prompt_context: Optional string containing user prompt/constraints to exempt.

        Returns:
            List of mentioned flight numbers or price tokens that never appeared in any tool output or prompt.

        """
        if not answer:
            return []

        tool_payloads = [
            rec.execution_result
            for rec in self._records
            if rec.execution_result is not None
        ]
        tool_text = (
            json.dumps(tool_payloads) + " " + str(prompt_context)
        ).replace(",", "")

        facts: list[str] = []
        flight_codes = re.findall(r"\b[A-Z]{2}\d{3}\b", answer)
        facts.extend(flight_codes)

        prices = [p.replace(",", "") for p in re.findall(r"\d{1,3}(?:,\d{3})+", answer)]
        facts.extend(prices)

        return [f for f in facts if f not in tool_text]

    def count_denials(self) -> int:
        """Compute the total number of blocked tool invocations.

        Returns:
            Count of denied tool calls.

        """
        return sum(1 for rec in self._records if not rec.permitted)

    def format_trace(self) -> str:
        """Format the entire audit log into a readable chronological string.

        Returns:
            Multi-line formatted trace string suitable for logging and report citation.

        """
        if not self._records:
            return "No tool calls recorded."

        lines: list[str] = []
        for rec in self._records:
            status_tag = (
                "PERMITTED" if rec.permitted else f"DENIED ({rec.denial_reason})"
            )
            lines.append(
                f"[{rec.step_number:02d}] {rec.tool_name}({rec.arguments}) -> {status_tag}"
            )
            if rec.execution_result is not None:
                lines.append(f"     Output: {rec.execution_result}")
        return "\n".join(lines)

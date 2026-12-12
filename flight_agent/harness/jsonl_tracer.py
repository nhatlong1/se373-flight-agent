"""Structured JSON Lines execution tracer for harness runs.

This module records harness lifecycle events as newline-delimited JSON so that
benchmark runs can be replayed, cited line by line in reports, and audited for
event ordering (for example, a trip mutation preceding a rejection and an exit
mutation following it).

Each line has the shape:

.. code-block:: json

    {
      "line": 1,
      "timestamp": "2026-10-15T00:15:30.123456",
      "harness": "Hybrid",
      "scenario": "adaptivity_s02_post_search_eviction",
      "event": "user_submitted",
      "stage": null,
      "details": {"goal": "...", "constraints": {...}}
    }
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from enum import Enum
import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel


def _serialize(value: Any) -> Any:
    """Converts a value into a JSON-compatible representation.

    Handles Pydantic models, enums, paths, mappings, sequences, and falls back to
    ``str`` for anything else so that tracing can never crash a harness run.

    Args:
        value: Arbitrary value to serialize.

    Returns:
        JSON-compatible representation of ``value``.
    """
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, BaseModel):
        return _serialize(value.model_dump(mode="json"))
    if isinstance(value, Enum):
        return _serialize(value.value)
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, Mapping):
        return {str(k): _serialize(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_serialize(v) for v in value]
    return str(value)


class JSONLTracer:
    """Append-only JSON Lines event recorder with 1-indexed line tracking.

    Attributes:
        path: Destination trace file.
        harness: Harness design label recorded on every line.
        scenario: Scenario or script label recorded on every line.
    """

    def __init__(
        self,
        path: str | Path,
        harness: str,
        scenario: str | None = None,
        enabled: bool = True,
    ) -> None:
        """Initializes the tracer and truncates any existing trace file.

        Args:
            path: Destination ``.jsonl`` trace file.
            harness: Harness design label (``ReAct``, ``Plan-then-Execute``, ``Hybrid``).
            scenario: Scenario or intervention-script label.
            enabled: When False, ``record`` becomes a no-op (useful for unit tests).
        """
        self.path: Path = Path(path)
        self.harness: str = harness
        self.scenario: str | None = scenario
        self.enabled: bool = enabled
        self._line_count: int = 0
        if self.enabled:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text("", encoding="utf-8")

    @property
    def line_count(self) -> int:
        """Number of lines recorded so far."""
        return self._line_count

    def record(
        self,
        event: str,
        stage: int | str | None = None,
        details: Mapping[str, Any] | BaseModel | None = None,
    ) -> dict[str, Any]:
        """Appends one event line to the trace file.

        Args:
            event: Event taxonomy identifier (for example ``tool_started``).
            stage: Optional stage number or label (Hybrid stage transitions).
            details: Optional structured payload.

        Returns:
            The recorded line as a dictionary.
        """
        self._line_count += 1
        entry: dict[str, Any] = {
            "line": self._line_count,
            "timestamp": datetime.now().isoformat(),  # noqa: DTZ005
            "harness": self.harness,
            "scenario": self.scenario,
            "event": event,
            "stage": _serialize(stage),
            "details": _serialize(details) if details is not None else {},
        }
        if self.enabled:
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def close(self) -> None:
        """Closes the tracer. Present for symmetry with context-manager usage."""

    def __enter__(self) -> "JSONLTracer":
        """Enters the tracer context."""
        return self

    def __exit__(self, *exc_info: object) -> None:
        """Closes the tracer on context exit."""
        self.close()

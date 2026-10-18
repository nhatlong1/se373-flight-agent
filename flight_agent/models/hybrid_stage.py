"""Hybrid (Plan-then-ReAct) macro planning and stage models.

In the Hybrid harness architecture, execution is partitioned into a macro plan
of semantic stages (milestones), each executed by a bounded, goal-directed ReAct
loop with tool filtering and harness verification before proceeding.
"""

from enum import Enum

from pydantic import BaseModel, Field

from flight_agent.models.flight import Flight


class StageType(str, Enum):
    """Categorical classification of hybrid execution stages."""

    DISCOVERY = "DISCOVERY"
    RESERVATION = "RESERVATION"
    SETTLEMENT = "SETTLEMENT"
    VERIFICATION = "VERIFICATION"


class StageStatus(str, Enum):
    """Lifecycle status of a hybrid execution stage."""

    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class HybridStageContext(BaseModel):
    """Typed cross-stage state accumulator for the Hybrid harness.

    Attributes:
        discovered_flights: Full Flight records discovered via search or detail lookups.
        booking_code: Active reservation identifier produced during the reservation stage.
        amount_vnd: Active reservation fare in VND.
    """

    discovered_flights: list[Flight] = Field(
        default_factory=list,
        description="Full Flight objects discovered in Stage 1",
    )
    booking_code: str | None = Field(
        default=None,
        description="Reservation code created in Stage 2",
    )
    amount_vnd: int | None = Field(
        default=None,
        ge=0,
        description="Reservation fare in VND",
    )


class HybridStage(BaseModel):
    """A semantic milestone within the Hybrid execution architecture.

    Attributes:
        stage_id: 1-indexed sequential milestone index.
        stage_type: Semantic classification of the stage.
        name: Human-readable stage title.
        objective: Specific objective and success criteria for this stage.
        allowed_tools: Restrictive subset of tools permitted during this stage.
        max_react_steps: Maximum micro-ReAct iterations allowed for this stage.
        status: Current execution status of the stage.
        stage_output: Output summary or data payload produced by the stage.
    """

    stage_id: int = Field(..., ge=1, description="Sequential stage index")
    stage_type: StageType = Field(..., description="Stage semantic category")
    name: str = Field(..., description="Display title for stage")
    objective: str = Field(..., description="Goal and acceptance criteria for stage")
    allowed_tools: list[str] = Field(..., description="Tools permitted in this stage")
    max_react_steps: int = Field(
        default=4, ge=1, description="Max micro ReAct iterations"
    )
    status: StageStatus = Field(
        default=StageStatus.PENDING, description="Execution status"
    )
    stage_output: str | None = Field(
        default=None, description="Output summary produced"
    )


class HybridPlan(BaseModel):
    """Macro plan containing sequential stages for the Hybrid harness.

    Attributes:
        plan_id: Unique identifier for the hybrid plan.
        user_goal: The user prompt or booking goal driving the plan.
        stages: Ordered list of HybridStage milestones.
    """

    plan_id: str = Field(..., description="Unique plan identifier")
    user_goal: str = Field(..., description="High-level user goal")
    stages: list[HybridStage] = Field(
        default_factory=list, description="Ordered stages"
    )

    def get_stage(self, stage_id: int) -> HybridStage | None:
        """Retrieves a stage by its sequential identifier.

        Args:
            stage_id: Target stage index.

        Returns:
            The matching HybridStage, or None if not found.
        """
        for stage in self.stages:
            if stage.stage_id == stage_id:
                return stage
        return None

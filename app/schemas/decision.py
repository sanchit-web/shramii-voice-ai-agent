
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class DecisionAction(str, Enum):
    CONFIRM = "confirm"
    CANCEL = "cancel"
    RESCHEDULE = "reschedule"
    WAITLIST = "waitlist"
    HUMAN_HANDOFF = "human_handoff"


class EscalationReason(str, Enum):
    NONE = "none"
    AMBIGUOUS_INPUT = "ambiguous_input"
    CUSTOMER_UNAVAILABLE = "customer_unavailable"
    SAFETY_RISK = "safety_risk"
    UNKNOWN_PRICE = "unknown_price"
    NO_AVAILABLE_SLOT = "no_available_slot"
    BOOKING_CONFLICT = "booking_conflict"
    LOW_CONFIDENCE = "low_confidence"
    OTHER = "other"


class AgentDecision(BaseModel):
    """Structured decision produced by the Decision Agent."""

    model_config = ConfigDict(extra="forbid")

    customer_id: int = Field(gt=0)
    visit_id: int | None = Field(default=None, gt=0)

    action: DecisionAction
    reason: str = Field(min_length=5, max_length=500)

    escalation_reason: EscalationReason = EscalationReason.NONE
    requires_human: bool = False

    technician_id: int | None = Field(default=None, gt=0)
    scheduled_date: str | None = None
    start_time: str | None = None
    end_time: str | None = None

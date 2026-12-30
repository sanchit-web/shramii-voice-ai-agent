from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class CallStatus(str, Enum):
    ANSWERED = "answered"
    NO_ANSWER = "no_answer"
    FAILED = "failed"


class CallAction(str, Enum):
    CONFIRM = "confirm"
    CANCEL = "cancel"
    RESCHEDULE = "reschedule"
    INVALID = "invalid"
    NO_RESPONSE = "no_response"
    DO_NOT_CALL = "do_not_call"


class CallInput(BaseModel):
    """Represents an incoming customer keypad response."""

    model_config = ConfigDict(extra="forbid")

    customer_id: int = Field(gt=0)
    visit_id: int = Field(gt=0)

    status: CallStatus
    response_key: str | None = Field(default=None, max_length=10)

    attempt_number: int = Field(default=1, ge=1)


class CallOutcome(BaseModel):
    """Represents the interpreted outcome of an outbound call."""

    model_config = ConfigDict(extra="forbid")

    customer_id: int
    visit_id: int

    status: CallStatus
    action: CallAction

    retry_required: bool = False
    message: str
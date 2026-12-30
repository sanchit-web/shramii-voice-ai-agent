
from pydantic import BaseModel, ConfigDict


class WorkflowResponse(BaseModel):
    """Standard response returned after workflow execution."""

    model_config = ConfigDict(extra="forbid")

    customer_id: int
    visit_id: int

    current_step: str
    completed: bool

    final_message: str

    requires_human: bool = False
    human_reason: str | None = None

    dnc_blocked: bool = False

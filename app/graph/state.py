
from typing import NotRequired, TypedDict

from app.schemas.appointment import AppointmentDetails
from app.schemas.call import CallOutcome
from app.schemas.decision import AgentDecision


class AgentState(TypedDict):
    """Shared state passed between LangGraph nodes."""

    # Identifiers
    customer_id: int
    visit_id: int

    # Calling Agent
    call_outcome: NotRequired[CallOutcome]
    call_transcript: NotRequired[str]
    response_text: NotRequired[str]

    # Detail Agent
    appointment_details: NotRequired[AppointmentDetails]
    extracted_details: NotRequired[dict]

    # RAG
    faq_context: NotRequired[str]
    faq_answer: NotRequired[str]

    # Decision Agent
    decision: NotRequired[AgentDecision]

    # Human handoff
    requires_human: NotRequired[bool]
    human_reason: NotRequired[str]

    # Workflow control
    current_step: NotRequired[str]
    retry_count: NotRequired[int]
    errors: NotRequired[list[str]]

    # Final result
    final_message: NotRequired[str]
    completed: NotRequired[bool]

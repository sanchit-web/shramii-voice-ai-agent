from typing import NotRequired, TypedDict

from app.schemas.appointment import AppointmentDetails
from app.schemas.call import CallInput, CallOutcome
from app.schemas.decision import AgentDecision


class AgentState(TypedDict):
    """Shared state passed between LangGraph nodes."""

    # Identifiers
    customer_id: int
    visit_id: int

    # Initial call input
    call_input: NotRequired[CallInput]

    # Calling Agent
    call_outcome: NotRequired[CallOutcome]
    call_transcript: NotRequired[str]
    response_text: NotRequired[str]

    # Do Not Call (DNC)
    dnc_requested: NotRequired[bool]
    dnc_blocked: NotRequired[bool]
    dnc_reason: NotRequired[str]

    # Detail collection and extraction
    customer_message: NotRequired[str]
    existing_details: NotRequired[dict]
    appointment_details: NotRequired[AppointmentDetails]
    extracted_details: NotRequired[dict]
    missing_fields: NotRequired[list[str]]

    # RAG
    question: NotRequired[str]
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
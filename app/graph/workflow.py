import re

from langgraph.graph import END, StateGraph

from app.agents.calling_agent import calling_agent
from app.agents.detail_agent import detail_agent
from app.agents.extraction_agent import ExtractionAgent
from app.agents.decision_agent import decision_agent

from app.database.postgres import SessionLocal
from app.services.call_service import call_service

from app.rag.answer_generator import rag_answer_generator

from app.schemas.appointment import AppointmentDetails
from app.schemas.call import CallAction, CallOutcome, CallStatus
from app.schemas.decision import EscalationReason
from app.schemas.call import CallInput
from app.graph.state import AgentState


extraction_agent = ExtractionAgent()


# ---------------------------------------------------------
# DNC HELPERS
# ---------------------------------------------------------

def _is_dnc_request(text: str) -> bool:
    """Detect explicit requests to stop future calls."""

    normalized = re.sub(r"\s+", " ", text.lower()).strip()

    patterns = (
        r"\bdo not call\b",
        r"\bdon't call\b",
        r"\bstop calling\b",
        r"\bnever call\b",
        r"\bremove me from (your )?call(ing)? list\b",
        r"\bno more calls\b",
        r"\bdo not contact\b",
        r"\bmat call karna\b",
        r"\bphone mat karna\b",
        r"\bdobara call mat karna\b",
        r"\bcall band karo\b",
        r"\bab call mat karna\b",
    )

    return any(re.search(pattern, normalized) for pattern in patterns)


def _customer_text(state: AgentState) -> str:
    """Combine available customer-provided text."""

    fields = (
        state.get("customer_message", ""),
        state.get("response_text", ""),
        state.get("call_transcript", ""),
    )

    return " ".join(text for text in fields if text)


def _save_outcome(state: AgentState, outcome: CallOutcome) -> None:
    """Persist an outbound call attempt."""

    call_input = state.get("call_input")

    if call_input is None:
        return

    with SessionLocal() as db:
        call_service.save_call_response(db, call_input, outcome)


def _human_handoff(
    state: AgentState,
    reason: EscalationReason,
    context: str,
) -> dict:
    """Create a structured human-escalation result."""

    decision = decision_agent.escalate_decision(
        customer_id=state["customer_id"],
        visit_id=state.get("visit_id"),
        reason=reason,
        context=context,
    )

    return {
        "decision": decision,
        "requires_human": True,
        "human_reason": context,
        "final_message": decision.reason,
        "current_step": "human_handoff",
        "completed": True,
    }


# ---------------------------------------------------------
# NODE 1: CALLING AGENT + DNC
# ---------------------------------------------------------

def calling_node(state: AgentState) -> dict:
    """Check DNC, process the call and persist its outcome."""

    try:
        customer_id = state["customer_id"]
        call_input = state.get("call_input")

        if isinstance(call_input, dict):
            call_input = CallInput.model_validate(call_input)

        if call_input is None:
            raise ValueError("Call input is missing.")

        if call_input.customer_id != customer_id:
            raise ValueError("Call input customer ID does not match graph state.")

        # Check whether this customer has already opted out.
        with SessionLocal() as db:
            if not call_service.can_initiate_call(db, customer_id):
                return {
                    "dnc_blocked": True,
                    "dnc_reason": "Customer previously requested no further calls.",
                    "requires_human": False,
                    "current_step": "dnc_blocked",
                    "final_message": (
                        "This customer has opted out of calls. "
                        "No further outbound calls are permitted."
                    ),
                    "completed": True,
                }

        # Detect a new DNC request before processing keypad input.
        customer_text = _customer_text(state)

        if _is_dnc_request(customer_text):
            outcome = CallOutcome(
                customer_id=customer_id,
                visit_id=call_input.visit_id,
                status=CallStatus.ANSWERED,
                action=CallAction.DO_NOT_CALL,
                retry_required=False,
                message="Customer requested no further calls.",
            )

            with SessionLocal() as db:
                marked = call_service.mark_do_not_call(db, customer_id)

                if not marked:
                    raise ValueError(
                        f"Customer {customer_id} was not found."
                    )

                call_service.save_call_response(
                    db,
                    call_input,
                    outcome,
                )

            return {
                "call_outcome": outcome,
                "dnc_requested": True,
                "dnc_blocked": True,
                "dnc_reason": "Customer explicitly requested no further calls.",
                "requires_human": False,
                "current_step": "dnc_requested",
                "final_message": (
                    "Your request has been recorded. "
                    "We will not make further outbound calls to you."
                ),
                "completed": True,
            }

        # Normal keypad processing.
        outcome = calling_agent.process_response(call_input)

        _save_outcome(state, outcome)

        return {
            "call_outcome": outcome,
            "current_step": "calling",
            "retry_count": call_input.attempt_number,
        }

    except Exception as exc:
        return {
            "errors": state.get("errors", []) + [str(exc)],
            "requires_human": True,
            "human_reason": "Calling workflow failed.",
            "final_message": (
                "The call could not be processed safely. "
                "Human assistance is required."
            ),
            "current_step": "human_handoff",
            "completed": True,
        }


# ---------------------------------------------------------
# ROUTING AFTER CALL
# ---------------------------------------------------------

def route_after_call(state: AgentState) -> str:
    """Choose the next node based on the call result."""

    if state.get("dnc_requested") or state.get("dnc_blocked"):
        return "finalize"

    if state.get("requires_human"):
        return "human_handoff"

    outcome = state.get("call_outcome")

    if outcome is None:
        return "human_handoff"

    if outcome.retry_required:
        return "finalize"

    if outcome.action in {
        CallAction.INVALID,
        CallAction.NO_RESPONSE,
        CallAction.DO_NOT_CALL,
    }:
        return "finalize"

    if state.get("question"):
        return "rag"

    if outcome.action == CallAction.RESCHEDULE:
        return "extract_details"

    return "decision"


# ---------------------------------------------------------
# NODE 2: EXTRACTION AGENT
# ---------------------------------------------------------


def extraction_node(state: AgentState) -> dict:
    """Extract appointment details and detect urgent safety issues."""

    try:
        message = state.get("customer_message", "")

        if not message.strip():
            return _human_handoff(
                state,
                EscalationReason.AMBIGUOUS_INPUT,
                "No customer message was provided for rescheduling.",
            )

        # Check for urgent safety issues before normal extraction.
        if detail_agent.detect_safety_issue(message):
            return {
                "requires_human": True,
                "human_reason": (
                    "Urgent safety issue detected in customer message."
                ),
                "final_message": (
                    "A potential safety issue has been reported. "
                    "Please stop using the appliance and keep away "
                    "from it. Human assistance is being arranged."
                ),
                "current_step": "human_handoff",
                "completed": True,
            }

        existing = state.get("existing_details", {})

        extracted = extraction_agent.extract_details(
            customer_message=message,
            existing_details=existing,
        )

        extracted_dict = extracted.model_dump(mode="python")

        return {
            "extracted_details": extracted_dict,
            "missing_fields": extracted.missing_fields,
            "current_step": "extraction",
        }

    except Exception as exc:
        return {
            "errors": state.get("errors", []) + [str(exc)],
            "requires_human": True,
            "human_reason": "Appointment detail extraction failed.",
            "final_message": (
                "We could not process the appointment details. "
                "Human assistance is required."
            ),
            "completed": True,
        }


def route_after_extraction(state: AgentState) -> str:
    """Check ambiguity, conflicts and missing details."""

    if state.get("requires_human"):
        return "human_handoff"

    details = state.get("extracted_details", {})

    if details.get("is_ambiguous"):
        return "ambiguous_handoff"

    if details.get("has_conflicting_information"):
        return "conflict_handoff"

    if state.get("missing_fields"):
        return "collect_details"

    return "decision"


# ---------------------------------------------------------
# NODE 3: DETAIL AGENT
# ---------------------------------------------------------

def detail_collection_node(state: AgentState) -> dict:
    """Merge extracted details and ask for missing information."""

    extracted = state.get("extracted_details", {})
    existing = state.get("existing_details", {})

    result = detail_agent.process_turn(
        existing_details=existing,
        new_details=extracted,
    )

    return {
        "existing_details": result["collected_details"],
        "missing_fields": result["missing_fields"],
        "final_message": result["next_question"],
        "current_step": "detail_collection",
        "completed": False,
    }


# ---------------------------------------------------------
# NODE 4: RAG
# ---------------------------------------------------------

def rag_node(state: AgentState) -> dict:
    """Answer questions using RAG, escalating safety risks."""

    try:
        question = state.get("question", "")
        customer_text = _customer_text(state)
        safety_text = f"{question} {customer_text}".lower()

        if not question.strip():
            return _human_handoff(
                state,
                EscalationReason.UNKNOWN_PRICE,
                "Customer question was empty.",
            )

        safety_keywords = (
            "burning smell",
            "smoke",
            "sparking",
            "fire",
            "जलने की गंध",
            "धुआं",
            "आग",
        )

        if any(keyword in safety_text for keyword in safety_keywords):
            return _human_handoff(
                state,
                EscalationReason.SAFETY_RISK,
                "Potential appliance safety hazard reported.",
            )

        result = rag_answer_generator.answer_question(question)

        if result["requires_human"]:
            return _human_handoff(
                state,
                EscalationReason.UNKNOWN_PRICE,
                question,
            )

        return {
            "faq_answer": result["answer"],
            "faq_context": ", ".join(result["sources"]),
            "final_message": result["answer"],
            "current_step": "rag",
            "requires_human": False,
            "completed": True,
        }

    except Exception as exc:
        return {
            "errors": state.get("errors", []) + [str(exc)],
            "requires_human": True,
            "human_reason": "Knowledge-base retrieval failed.",
            "final_message": (
                "We could not verify the requested information. "
                "Human assistance is required."
            ),
            "completed": True,
        }


# ---------------------------------------------------------
# NODE 5: DECISION AND SCHEDULING AGENT
# ---------------------------------------------------------

def decision_node(state: AgentState) -> dict:
    """Execute the appropriate appointment decision."""

    try:
        outcome = state.get("call_outcome")

        if outcome is None:
            return _human_handoff(
                state,
                EscalationReason.OTHER,
                "Call outcome is missing.",
            )

        with SessionLocal() as db:

            if outcome.action == CallAction.CONFIRM:

                decision = decision_agent.confirm_appointment(
                    db=db,
                    customer_id=state["customer_id"],
                    visit_id=state["visit_id"],
                )

            elif outcome.action == CallAction.CANCEL:

                decision = decision_agent.cancel_appointment(
                    db=db,
                    customer_id=state["customer_id"],
                    visit_id=state["visit_id"],
                )

            elif outcome.action == CallAction.RESCHEDULE:

                raw_details = state.get("existing_details", {})

                if not raw_details:
                    raw_details = state.get("extracted_details", {})

                appointment_details = AppointmentDetails(
                    customer_id=state["customer_id"],
                    visit_id=state["visit_id"],
                    **{
                        key: raw_details[key]
                        for key in (
                            "appliance_type",
                            "problem_description",
                            "landmark",
                            "preferred_time",
                        )
                        if key in raw_details
                    },
                )

                decision = decision_agent.reschedule_appointment(
                    db=db,
                    details=appointment_details,
                )

            else:
                return _human_handoff(
                    state,
                    EscalationReason.OTHER,
                    "Unsupported appointment action.",
                )

        return {
            "decision": decision,
            "requires_human": decision.requires_human,
            "human_reason": (
                decision.reason if decision.requires_human else ""
            ),
            "current_step": "decision",
        }

    except Exception as exc:
        return {
            "errors": state.get("errors", []) + [str(exc)],
            "requires_human": True,
            "human_reason": "Appointment decision failed.",
            "final_message": (
                "The appointment could not be processed safely. "
                "Human assistance is required."
            ),
            "completed": True,
        }


def route_after_decision(state: AgentState) -> str:
    if state.get("requires_human"):
        return "human_handoff"

    return "finalize"


# ---------------------------------------------------------
# NODE 6: HUMAN HANDOFF
# ---------------------------------------------------------


def human_handoff_node(state: AgentState) -> dict:
    """Preserve and classify specific escalation reasons."""

    details = state.get("extracted_details", {})
    existing_decision = state.get("decision")

    if details.get("is_ambiguous"):
        reason = details.get("ambiguity_reason") or (
            "Customer provided ambiguous appointment information."
        )
        escalation_reason = EscalationReason.AMBIGUOUS_INPUT

    elif details.get("has_conflicting_information"):
        reason = details.get("conflict_reason") or (
            "Customer provided conflicting appointment information."
        )
        escalation_reason = EscalationReason.BOOKING_CONFLICT

    elif existing_decision is not None:
        return {
            "requires_human": True,
            "human_reason": existing_decision.reason,
            "final_message": existing_decision.reason,
            "current_step": "human_handoff",
            "completed": True,
        }

    else:
        reason = state.get(
            "human_reason",
            "The request requires human assistance.",
        )

        escalation_reason = (
            EscalationReason.SAFETY_RISK
            if "safety" in reason.lower() or "urgent" in reason.lower()
            else EscalationReason.OTHER
        )

    result = _human_handoff(state, escalation_reason, reason)

    # Preserve the detailed safety instruction for the customer.
    if escalation_reason == EscalationReason.SAFETY_RISK:
        result["final_message"] = state.get("final_message") or result["final_message"]

    return result



# ---------------------------------------------------------
# NODE 7: FINALIZE
# ---------------------------------------------------------

def finalize_node(state: AgentState) -> dict:
    """Prepare the final customer-facing result."""

    if state.get("final_message"):
        return {
            "completed": True,
            "current_step": "completed",
        }

    outcome = state.get("call_outcome")
    decision = state.get("decision")

    if outcome and outcome.retry_required:
        message = outcome.message + " Please retry the call."

    elif outcome and outcome.action == CallAction.INVALID:
        message = outcome.message

    elif outcome and outcome.action == CallAction.NO_RESPONSE:
        message = outcome.message

    elif decision:
        message = decision.reason

    else:
        message = "The workflow finished without a final decision."

    return {
        "final_message": message,
        "current_step": "completed",
        "completed": True,
    }


# ---------------------------------------------------------
# GRAPH ROUTING HELPERS
# ---------------------------------------------------------

def route_after_rag(state: AgentState) -> str:
    if state.get("requires_human"):
        return "human_handoff"

    return "finalize"


def route_after_detail_collection(state: AgentState) -> str:
    if state.get("requires_human"):
        return "human_handoff"

    return "finalize"


# ---------------------------------------------------------
# BUILD LANGGRAPH WORKFLOW
# ---------------------------------------------------------

def route_initial_input(state: AgentState) -> str:
    """Route workflow based on the type of incoming request."""

    if state.get("call_input") is not None:
        return "calling"

    if state.get("customer_message"):
        return "extract_details"

    if state.get("question"):
        return "rag"

    return "human_handoff"

def build_workflow():
    """Build and compile the Shramii customer service graph."""

    graph = StateGraph(AgentState)

    graph.add_node("calling", calling_node)
    graph.add_node("extract_details", extraction_node)
    graph.add_node("collect_details", detail_collection_node)
    graph.add_node("rag", rag_node)
    graph.add_node("decision", decision_node)
    graph.add_node("human_handoff", human_handoff_node)
    graph.add_node("finalize", finalize_node)

    graph.set_conditional_entry_point(
    route_initial_input,
    {
        "calling": "calling",
        "extract_details": "extract_details",
        "rag": "rag",
        "human_handoff": "human_handoff",
    },
)

    graph.add_conditional_edges(
        "calling",
        route_after_call,
        {
            "extract_details": "extract_details",
            "decision": "decision",
            "rag": "rag",
            "human_handoff": "human_handoff",
            "finalize": "finalize",
        },
    )

    graph.add_conditional_edges(
        "extract_details",
        route_after_extraction,
        {
            "collect_details": "collect_details",
            "decision": "decision",
            "ambiguous_handoff": "human_handoff",
            "conflict_handoff": "human_handoff",
            "human_handoff": "human_handoff",
        },
    )

    graph.add_edge("collect_details", "finalize")

    graph.add_conditional_edges(
        "decision",
        route_after_decision,
        {
            "human_handoff": "human_handoff",
            "finalize": "finalize",
        },
    )

    graph.add_conditional_edges(
        "rag",
        route_after_rag,
        {
            "human_handoff": "human_handoff",
            "finalize": "finalize",
        },
    )

    graph.add_edge("human_handoff", END)
    graph.add_edge("finalize", END)

    return graph.compile()


workflow = build_workflow()
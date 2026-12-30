
import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.graph.workflow import workflow
from app.schemas.api import WorkflowRequest
from app.schemas.api_response import WorkflowResponse
from app.services.mongo_persistence import mongo_persistence


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["AI Workflow"])


def serialize_value(value):
    """Convert Pydantic models and nested values into MongoDB-safe data."""

    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")

    if isinstance(value, dict):
        return {
            key: serialize_value(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [serialize_value(item) for item in value]

    return value


@router.post("/workflow/process", response_model=WorkflowResponse)
def process_workflow(payload: WorkflowRequest):

    initial_state = {
        "customer_id": payload.customer_id,
        "visit_id": payload.visit_id,
    }

    if payload.call_input is not None:
        initial_state["call_input"] = payload.call_input

    if payload.customer_message is not None:
        initial_state["customer_message"] = payload.customer_message

    if payload.question is not None:
        initial_state["question"] = payload.question

    if payload.call_transcript is not None:
        initial_state["call_transcript"] = payload.call_transcript

    # Step 1: Execute the LangGraph workflow.
    try:
        result = workflow.invoke(initial_state)

    except Exception as exc:
        logger.exception(
            "Workflow execution failed for customer_id=%s, visit_id=%s",
            payload.customer_id,
            payload.visit_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Workflow execution failed.",
        ) from exc

    # Step 2: Persist workflow results in MongoDB.
    # MongoDB failure must not invalidate successful workflow execution.
    try:
        mongo_persistence.save_call_transcript(
            customer_id=payload.customer_id,
            visit_id=payload.visit_id,
            transcript=result.get("call_transcript", ""),
        )

        mongo_persistence.save_extracted_details(
            customer_id=payload.customer_id,
            visit_id=payload.visit_id,
            details=serialize_value(
                result.get("extracted_details", {})
            ),
        )

        decision = result.get("decision")

        if decision is not None or result.get("requires_human"):
            mongo_persistence.save_decision_log(
                customer_id=payload.customer_id,
                visit_id=payload.visit_id,
                decision=serialize_value(decision) if decision else {},
                requires_human=result.get("requires_human", False),
                human_reason=result.get("human_reason"),
            )

    except Exception:
        logger.exception(
            "MongoDB persistence failed for customer_id=%s, visit_id=%s",
            payload.customer_id,
            payload.visit_id,
        )

    # Step 3: Return the workflow result.
    return WorkflowResponse(
        customer_id=payload.customer_id,
        visit_id=payload.visit_id,
        current_step=result.get("current_step", "unknown"),
        completed=result.get("completed", False),
        final_message=result.get(
            "final_message",
            "Workflow completed without a final message.",
        ),
        requires_human=result.get("requires_human", False),
        human_reason=result.get("human_reason"),
        dnc_blocked=result.get("dnc_blocked", False),
    )

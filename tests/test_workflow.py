
import uuid

import pytest

from app.database.models import CallResponse, Customer
from app.database.postgres import SessionLocal
from app.graph.workflow import calling_node, workflow
from app.schemas.call import CallAction, CallInput, CallStatus
from app.schemas.decision import EscalationReason
from app.schemas.extraction import ExtractedAppointmentDetails
from app.schemas.appointment import ApplianceType


@pytest.fixture
def customer():
    db = SessionLocal()

    test_customer = Customer(
        name="Workflow DNC Test",
        phone=f"+91{uuid.uuid4().int % 10**10:010d}",
        address="Test Address",
        do_not_call=False,
    )

    db.add(test_customer)
    db.commit()
    customer_id = test_customer.id
    db.close()

    yield customer_id

    cleanup_db = SessionLocal()
    cleanup_db.query(CallResponse).filter(
        CallResponse.customer_id == customer_id
    ).delete(synchronize_session=False)

    test_customer = cleanup_db.get(Customer, customer_id)
    if test_customer:
        cleanup_db.delete(test_customer)

    cleanup_db.commit()
    cleanup_db.close()


def make_state(customer_id, message="", response_key="1"):
    return {
        "customer_id": customer_id,
        "visit_id": 1,
        "call_input": CallInput(
            customer_id=customer_id,
            visit_id=1,
            status=CallStatus.ANSWERED,
            response_key=response_key,
        ),
        "customer_message": message,
    }


def test_workflow_records_new_dnc_request(customer):
    result = calling_node(
        make_state(customer, "Please do not call me again.")
    )

    assert result["dnc_requested"] is True
    assert result["dnc_blocked"] is True
    assert result["call_outcome"].action == CallAction.DO_NOT_CALL
    assert result["completed"] is True

    db = SessionLocal()
    saved_customer = db.get(Customer, customer)

    assert saved_customer.do_not_call is True

    saved_response = db.query(CallResponse).filter(
        CallResponse.customer_id == customer
    ).first()

    assert saved_response is not None
    assert saved_response.response_text == (
        "Customer requested no further calls."
    )
    db.close()


def test_workflow_blocks_previously_opted_out_customer(customer):
    db = SessionLocal()
    saved_customer = db.get(Customer, customer)
    saved_customer.do_not_call = True
    db.commit()
    db.close()

    result = calling_node(make_state(customer))

    assert result["dnc_blocked"] is True
    assert result["completed"] is True
    assert "opted out" in result["final_message"].lower()


def test_workflow_processes_normal_keypad_response(customer):
    result = calling_node(make_state(customer, response_key="1"))

    assert result["call_outcome"].action == CallAction.CONFIRM
    assert result["current_step"] == "calling"


def test_workflow_detects_hindi_dnc_request(customer):
    result = calling_node(
        make_state(customer, "Ab mujhe dobara call mat karna.")
    )

    assert result["dnc_requested"] is True
    assert result["call_outcome"].action == CallAction.DO_NOT_CALL

    db = SessionLocal()
    saved_customer = db.get(Customer, customer)

    assert saved_customer.do_not_call is True
    db.close()


def test_workflow_routes_conflicting_details_to_human(
    customer, monkeypatch
):
    from app.graph.workflow import extraction_agent

    def mock_extract_details(customer_message, existing_details=None):
        return ExtractedAppointmentDetails(
            appliance_type=ApplianceType.AC,
            problem_description="Not cooling",
            landmark="Near main market",
            preferred_time="10 AM",
            missing_fields=[],
            is_ambiguous=False,
            ambiguity_reason=None,
            has_conflicting_information=True,
            conflict_reason=(
                "Customer provided contradictory appointment details."
            ),
        )

    monkeypatch.setattr(
        extraction_agent,
        "extract_details",
        mock_extract_details,
    )

    state = make_state(
        customer,
        message="I need to change my appointment details.",
        response_key="3",
    )

    result = workflow.invoke(state)

    assert result["current_step"] == "human_handoff"
    assert result["requires_human"] is True
    assert result["decision"].escalation_reason == (
        EscalationReason.BOOKING_CONFLICT
    )
    assert result["decision"].action.value == "human_handoff"


def test_workflow_escalates_burning_smell_safety_issue():
    state = {
        "customer_id": 10,
        "visit_id": 10,
        "customer_message": (
            "My refrigerator smells like something is burning. "
            "Please send someone urgently."
        ),
    }

    result = workflow.invoke(state)

    assert result["current_step"] == "human_handoff"
    assert result["completed"] is True
    assert result["requires_human"] is True
    assert "safety" in result["human_reason"].lower()
    assert "stop using the appliance" in result["final_message"].lower()
    assert "keep away" in result["final_message"].lower()

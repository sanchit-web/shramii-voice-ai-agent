
import pytest

from app.agents.calling_agent import CallingAgent
from app.schemas.call import (
    CallAction,
    CallInput,
    CallStatus,
)


@pytest.fixture
def agent():
    return CallingAgent()


def test_customer_confirms(agent):
    call = CallInput(
        customer_id=1,
        visit_id=1,
        status=CallStatus.ANSWERED,
        response_key="1",
    )

    result = agent.process_response(call)

    assert result.action == CallAction.CONFIRM
    assert result.retry_required is False


def test_customer_cancels(agent):
    call = CallInput(
        customer_id=1,
        visit_id=1,
        status=CallStatus.ANSWERED,
        response_key="2",
    )

    result = agent.process_response(call)

    assert result.action == CallAction.CANCEL
    assert result.retry_required is False


def test_customer_requests_reschedule(agent):
    call = CallInput(
        customer_id=1,
        visit_id=1,
        status=CallStatus.ANSWERED,
        response_key="3",
    )

    result = agent.process_response(call)

    assert result.action == CallAction.RESCHEDULE
    assert result.retry_required is False


def test_invalid_key_requests_retry(agent):
    call = CallInput(
        customer_id=1,
        visit_id=1,
        status=CallStatus.ANSWERED,
        response_key="7",
        attempt_number=1,
    )

    result = agent.process_response(call)

    assert result.action == CallAction.INVALID
    assert result.retry_required is True


def test_invalid_key_stops_after_max_attempts(agent):
    call = CallInput(
        customer_id=1,
        visit_id=1,
        status=CallStatus.ANSWERED,
        response_key="7",
        attempt_number=3,
    )

    result = agent.process_response(call)

    assert result.action == CallAction.INVALID
    assert result.retry_required is False


def test_no_answer_is_not_confirmation(agent):
    call = CallInput(
        customer_id=1,
        visit_id=1,
        status=CallStatus.NO_ANSWER,
        attempt_number=1,
    )

    result = agent.process_response(call)

    assert result.status == CallStatus.NO_ANSWER
    assert result.action == CallAction.NO_RESPONSE
    assert result.retry_required is True


def test_failed_call_can_be_retried(agent):
    call = CallInput(
        customer_id=1,
        visit_id=1,
        status=CallStatus.FAILED,
        attempt_number=1,
    )

    result = agent.process_response(call)

    assert result.status == CallStatus.FAILED
    assert result.retry_required is True


def test_invalid_key_on_second_attempt_still_retries(agent):
    call = CallInput(
        customer_id=1,
        visit_id=1,
        status=CallStatus.ANSWERED,
        response_key="7",
        attempt_number=2,
    )

    result = agent.process_response(call)

    assert result.action == CallAction.INVALID
    assert result.retry_required is True


def test_no_answer_stops_after_max_attempts(agent):
    call = CallInput(
        customer_id=1,
        visit_id=1,
        status=CallStatus.NO_ANSWER,
        attempt_number=3,
    )

    result = agent.process_response(call)

    assert result.action == CallAction.NO_RESPONSE
    assert result.retry_required is False


def test_failed_call_stops_after_max_attempts(agent):
    call = CallInput(
        customer_id=1,
        visit_id=1,
        status=CallStatus.FAILED,
        attempt_number=3,
    )

    result = agent.process_response(call)

    assert result.action == CallAction.NO_RESPONSE
    assert result.retry_required is False

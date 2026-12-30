
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_endpoint():
    """Verify that the API health endpoint works."""

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_invalid_request_rejected():
    """Verify that requests without workflow input are rejected."""

    payload = {
        "customer_id": 6,
        "visit_id": 6,
    }

    response = client.post(
        "/api/v1/workflow/process",
        json=payload,
    )

    assert response.status_code == 422


def test_valid_workflow_request():
    """Verify that a valid request executes the workflow."""

    payload = {
        "customer_id": 7,
        "visit_id": 7,
        "call_input": {
            "customer_id": 7,
            "visit_id": 7,
            "status": "no_answer",
            "response_key": None,
            "attempt_number": 1,
        },
    }

    with patch(
        "app.api.routes.mongo_persistence.save_call_transcript"
    ), patch(
        "app.api.routes.mongo_persistence.save_extracted_details"
    ), patch(
        "app.api.routes.mongo_persistence.save_decision_log"
    ):

        response = client.post(
            "/api/v1/workflow/process",
            json=payload,
        )

    assert response.status_code == 200
    assert response.json()["completed"] is True
    assert response.json()["customer_id"] == 7


def test_mongodb_failure_does_not_fail_workflow():
    """Verify that MongoDB failures do not invalidate workflow results."""

    payload = {
        "customer_id": 7,
        "visit_id": 7,
        "call_input": {
            "customer_id": 7,
            "visit_id": 7,
            "status": "no_answer",
            "response_key": None,
            "attempt_number": 1,
        },
    }

    with patch(
        "app.api.routes.mongo_persistence.save_call_transcript",
        side_effect=Exception("Simulated MongoDB failure"),
    ):

        response = client.post(
            "/api/v1/workflow/process",
            json=payload,
        )

    assert response.status_code == 200
    assert response.json()["completed"] is True


def test_workflow_failure_returns_500():
    """Verify that actual workflow failures return HTTP 500."""

    payload = {
        "customer_id": 7,
        "visit_id": 7,
        "call_input": {
            "customer_id": 7,
            "visit_id": 7,
            "status": "no_answer",
            "response_key": None,
            "attempt_number": 1,
        },
    }

    with patch(
        "app.api.routes.workflow.invoke",
        side_effect=Exception("Simulated workflow failure"),
    ):

        response = client.post(
            "/api/v1/workflow/process",
            json=payload,
        )

    assert response.status_code == 500
    assert response.json()["detail"] == "Workflow execution failed."
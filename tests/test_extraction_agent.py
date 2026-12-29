from unittest.mock import MagicMock

import pytest

from app.agents.extraction_agent import ExtractionAgent
from app.schemas.appointment import ApplianceType
from app.schemas.extraction import ExtractedAppointmentDetails


@pytest.fixture
def agent():
    instance = ExtractionAgent.__new__(ExtractionAgent)
    instance.chain = MagicMock()
    return instance


def test_extracts_structured_details(agent):
    expected = ExtractedAppointmentDetails(
        appliance_type=ApplianceType.AC,
        problem_description="Cooling issue",
        landmark="Green Park",
        preferred_time="Tomorrow afternoon",
    )

    agent.chain.invoke.return_value = expected

    result = agent.extract_details(
        "My AC is not cooling. Near Green Park. Tomorrow afternoon."
    )

    assert result.appliance_type == ApplianceType.AC
    assert result.landmark == "Green Park"
    assert result.preferred_time == "Tomorrow afternoon"


def test_extracts_missing_fields(agent):
    expected = ExtractedAppointmentDetails(
        appliance_type=ApplianceType.AC,
        problem_description="Cooling issue",
        missing_fields=["landmark", "preferred_time"],
    )

    agent.chain.invoke.return_value = expected

    result = agent.extract_details("My AC has a cooling issue.")

    assert "landmark" in result.missing_fields
    assert "preferred_time" in result.missing_fields


def test_detects_ambiguous_information(agent):
    expected = ExtractedAppointmentDetails(
        appliance_type=ApplianceType.AC,
        is_ambiguous=True,
        ambiguity_reason="The preferred time is unclear.",
    )

    agent.chain.invoke.return_value = expected

    result = agent.extract_details("Maybe come sometime.")

    assert result.is_ambiguous is True
    assert result.ambiguity_reason is not None


def test_detects_conflicting_information(agent):
    expected = ExtractedAppointmentDetails(
        appliance_type=ApplianceType.REFRIGERATOR,
        has_conflicting_information=True,
        conflict_reason="Customer corrected AC to refrigerator.",
    )

    agent.chain.invoke.return_value = expected

    result = agent.extract_details(
        "AC issue. Actually, refrigerator issue."
    )

    assert result.has_conflicting_information is True
    assert result.conflict_reason is not None


def test_rejects_empty_customer_message(agent):
    with pytest.raises(ValueError):
        agent.extract_details("   ")


def test_passes_existing_details_to_chain(agent):
    agent.chain.invoke.return_value = ExtractedAppointmentDetails(
        appliance_type=ApplianceType.AC,
        problem_description="Cooling issue",
    )

    existing = {
        "landmark": "Green Park",
    }

    agent.extract_details(
        "My AC has a cooling issue.",
        existing_details=existing,
    )

    agent.chain.invoke.assert_called_once_with(
        {
            "customer_message": "My AC has a cooling issue.",
            "existing_details": existing,
        }
    )

def test_recalculates_missing_fields(agent):
    extracted = ExtractedAppointmentDetails(
        appliance_type=ApplianceType.AC,
        problem_description="Cooling issue",
        landmark="Green Park",
        preferred_time=None,
        missing_fields=[],
    )

    result = agent._recalculate_missing_fields(extracted)

    assert result.missing_fields == ["preferred_time"]


def test_detects_conflict_with_existing_details(agent):
    extracted = ExtractedAppointmentDetails(
        appliance_type=ApplianceType.REFRIGERATOR,
        problem_description="Water leakage",
        landmark="Green Park",
        preferred_time="Tomorrow morning",
    )

    existing = {
        "appliance_type": ApplianceType.AC,
        "problem_description": "Cooling issue",
    }

    result = agent._validate_existing_conflicts(
        extracted,
        existing,
    )

    assert result.has_conflicting_information is True
    assert "appliance_type" in result.conflict_reason
    assert "problem_description" in result.conflict_reason


def test_does_not_flag_matching_existing_details(agent):
    extracted = ExtractedAppointmentDetails(
        appliance_type=ApplianceType.AC,
        problem_description="Cooling issue",
        landmark="Green Park",
        preferred_time="Tomorrow morning",
    )

    existing = {
        "appliance_type": ApplianceType.AC,
        "problem_description": "Cooling issue",
    }

    result = agent._validate_existing_conflicts(
        extracted,
        existing,
    )

    assert result.has_conflicting_information is False
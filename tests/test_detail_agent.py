
from app.agents.detail_agent import DetailAgent


def test_identifies_missing_fields():
    agent = DetailAgent()

    details = {
        "appliance_type": "AC",
        "problem_description": "Water leakage",
        "landmark": None,
        "preferred_time": "Afternoon",
    }

    assert agent.get_missing_fields(details) == ["landmark"]


def test_returns_next_question():
    agent = DetailAgent()

    details = {
        "appliance_type": "AC",
        "problem_description": None,
        "landmark": None,
        "preferred_time": None,
    }

    assert agent.get_next_question(details) == (
        "Could you describe the appliance problem?"
    )


def test_returns_no_question_when_complete():
    agent = DetailAgent()

    details = {
        "appliance_type": "AC",
        "problem_description": "Water leakage",
        "landmark": "Near main market",
        "preferred_time": "Afternoon",
    }

    assert agent.get_next_question(details) is None


def test_collection_is_complete():
    agent = DetailAgent()

    details = {
        "appliance_type": "AC",
        "problem_description": "Water leakage",
        "landmark": "Near main market",
        "preferred_time": "Afternoon",
    }

    assert agent.is_collection_complete(details) is True


def test_empty_strings_are_missing():
    agent = DetailAgent()

    details = {
        "appliance_type": "AC",
        "problem_description": "   ",
        "landmark": "",
        "preferred_time": "Afternoon",
    }

    assert agent.get_missing_fields(details) == [
        "problem_description",
        "landmark",
    ]


def test_merge_preserves_previously_collected_details():
    agent = DetailAgent()

    existing = {
        "appliance_type": "AC",
        "problem_description": "Water leakage",
        "landmark": None,
        "preferred_time": None,
    }

    new = {
        "appliance_type": None,
        "problem_description": None,
        "landmark": "Near main market",
        "preferred_time": None,
    }

    result = agent.merge_details(existing, new)

    assert result["appliance_type"] == "AC"
    assert result["problem_description"] == "Water leakage"
    assert result["landmark"] == "Near main market"


def test_merge_ignores_empty_new_values():
    agent = DetailAgent()

    existing = {
        "appliance_type": "AC",
        "problem_description": "Water leakage",
        "landmark": "Near main market",
        "preferred_time": "Afternoon",
    }

    new = {
        "appliance_type": "",
        "problem_description": "   ",
        "landmark": None,
        "preferred_time": "",
    }

    result = agent.merge_details(existing, new)

    assert result == existing


def test_process_turn_asks_for_next_missing_detail():
    agent = DetailAgent()

    existing = {
        "appliance_type": "AC",
        "problem_description": "Water leakage",
        "landmark": None,
        "preferred_time": None,
    }

    new = {
        "landmark": "Near main market",
        "preferred_time": None,
    }

    result = agent.process_turn(existing, new)

    assert result["collected_details"]["landmark"] == "Near main market"
    assert result["missing_fields"] == ["preferred_time"]
    assert result["next_question"] == "What time slot would you prefer?"
    assert result["is_complete"] is False


def test_process_turn_marks_collection_complete():
    agent = DetailAgent()

    existing = {
        "appliance_type": "AC",
        "problem_description": "Water leakage",
        "landmark": "Near main market",
        "preferred_time": None,
    }

    new = {
        "preferred_time": "Afternoon",
    }

    result = agent.process_turn(existing, new)

    assert result["missing_fields"] == []
    assert result["next_question"] is None
    assert result["is_complete"] is True

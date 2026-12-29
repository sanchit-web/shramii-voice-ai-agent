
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

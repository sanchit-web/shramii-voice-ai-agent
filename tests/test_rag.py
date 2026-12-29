from unittest.mock import MagicMock, patch

from app.rag.answer_generator import (
    RAGAnswerGenerator,
    UNKNOWN_ANSWER,
)


def make_document(content, source="appliance_faqs.md", category="faq"):
    document = MagicMock()
    document.page_content = content
    document.metadata = {
        "source": source,
        "category": category,
    }
    return document


@patch("app.rag.answer_generator.retrieve_documents")
def test_empty_retrieval_escalates_to_human(mock_retrieve):
    mock_retrieve.return_value = []

    generator = RAGAnswerGenerator()
    result = generator.answer_question("Unknown appliance question")

    assert result["known"] is False
    assert result["requires_human"] is True
    assert result["answer"] == UNKNOWN_ANSWER
    assert result["sources"] == []


@patch("app.rag.answer_generator.retrieve_documents")
def test_known_answer_does_not_escalate(mock_retrieve):
    mock_retrieve.return_value = [
        make_document("Dirty filters can cause cooling problems.")
    ]

    generator = RAGAnswerGenerator()

    mock_response = MagicMock()
    mock_response.content = (
        "Dirty air filters may cause cooling problems."
    )

    generator.chain = MagicMock()
    generator.chain.invoke.return_value = mock_response

    result = generator.answer_question("Why is my AC not cooling?")

    assert result["known"] is True
    assert result["requires_human"] is False
    assert "Dirty air filters" in result["answer"]
    assert result["sources"] == ["appliance_faqs.md"]


@patch("app.rag.answer_generator.retrieve_documents")
def test_unknown_answer_escalates_to_human(mock_retrieve):
    mock_retrieve.return_value = [
        make_document("AC filters require periodic cleaning.")
    ]

    generator = RAGAnswerGenerator()

    mock_response = MagicMock()
    mock_response.content = "UNKNOWN"

    generator.chain = MagicMock()
    generator.chain.invoke.return_value = mock_response

    result = generator.answer_question(
        "What is the motherboard replacement price?"
    )

    assert result["known"] is False
    assert result["requires_human"] is True
    assert result["answer"] == UNKNOWN_ANSWER
    assert result["sources"] == []


@patch("app.rag.answer_generator.retrieve_documents")
def test_duplicate_sources_are_removed(mock_retrieve):
    mock_retrieve.return_value = [
        make_document("AC FAQ content"),
        make_document("More AC FAQ content"),
        make_document(
            "AC pricing content",
            source="repair_price_list.md",
            category="pricing",
        ),
    ]

    generator = RAGAnswerGenerator()

    mock_response = MagicMock()
    mock_response.content = "AC service information."

    generator.chain = MagicMock()
    generator.chain.invoke.return_value = mock_response

    result = generator.answer_question("Tell me about AC service.")

    assert result["sources"] == [
        "appliance_faqs.md",
        "repair_price_list.md",
    ]
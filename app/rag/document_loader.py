from pathlib import Path

from langchain_core.documents import Document


KNOWLEDGE_BASE_DIR = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "knowledge_base"
)


def load_knowledge_documents() -> list[Document]:
    """
    Load Markdown knowledge-base documents.

    Each file becomes a LangChain Document with source
    and category metadata.
    """

    documents = []

    for file_path in KNOWLEDGE_BASE_DIR.rglob("*.md"):
        content = file_path.read_text(encoding="utf-8").strip()

        if not content:
            continue

        if file_path.parent.name == "faqs":
            category = "faq"
        elif file_path.parent.name == "pricing":
            category = "pricing"
        else:
            category = "general"

        documents.append(
            Document(
                page_content=content,
                metadata={
                    "source": file_path.name,
                    "category": category,
                    "file_path": str(file_path),
                },
            )
        )

    return documents
from sqlalchemy import delete, select

from langchain_core.documents import Document

from app.database.postgres import SessionLocal
from app.rag.vector_store import KnowledgeDocument
from app.rag.embeddings import (
    generate_embeddings,
    get_embedding_model,
)


def store_documents(documents: list[Document]) -> int:
    """
    Generate embeddings and store document chunks in PostgreSQL.

    Existing chunks from the same sources are replaced to avoid
    duplicate records when the knowledge base is re-ingested.
    """

    if not documents:
        return 0

    texts = [doc.page_content for doc in documents]
    vectors = generate_embeddings(texts)

    sources = {
        doc.metadata["source"]
        for doc in documents
    }

    records = []

    for doc, vector in zip(documents, vectors):
        records.append(
            KnowledgeDocument(
                content=doc.page_content,
                source=doc.metadata["source"],
                category=doc.metadata["category"],
                embedding=vector,
            )
        )

    with SessionLocal() as session:
        session.execute(
            delete(KnowledgeDocument).where(
                KnowledgeDocument.source.in_(sources)
            )
        )

        session.add_all(records)
        session.commit()

    return len(records)


def retrieve_documents(
    query: str,
    top_k: int = 3,
    category: str | None = None,
) -> list[Document]:
    """
    Retrieve the most relevant knowledge chunks using cosine distance.
    """

    if not query.strip():
        return []

    query_embedding = get_embedding_model().embed_query(query)

    distance = KnowledgeDocument.embedding.cosine_distance(
        query_embedding
    )

    statement = select(KnowledgeDocument).order_by(distance)

    if category:
        statement = statement.where(
            KnowledgeDocument.category == category
        )

    statement = statement.limit(top_k)

    with SessionLocal() as session:
        results = session.execute(statement).scalars().all()

        return [
            Document(
                page_content=record.content,
                metadata={
                    "source": record.source,
                    "category": record.category,
                },
            )
            for record in results
        ]
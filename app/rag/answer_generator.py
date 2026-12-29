from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

from app.core.config import get_settings
from app.rag.retriever import retrieve_documents


UNKNOWN_ANSWER = (
    "I don't have enough verified information to answer that."
)


class RAGAnswerGenerator:

    def __init__(self):
        settings = get_settings()

        self.llm = ChatGoogleGenerativeAI(
            model="gemini-3.5-flash-lite",
            google_api_key=settings.google_api_key,
        )

        self.prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """
                    You are Shramii's appliance repair support assistant.

                    Answer customer questions using ONLY the supplied
                    knowledge-base context.

                    Rules:
                    1. Never invent repair prices, policies, or technical facts.
                    2. If the context does not contain the answer,
                       return exactly: UNKNOWN
                    3. Do not estimate or guess prices.
                    4. If a question concerns a burning smell or immediate
                       safety risk, recommend stopping use and escalating
                       to a human support representative.
                    5. Keep answers concise and customer-friendly.
                    6. Knowledge-base prices are simulated assignment data,
                       not verified real-world Shramii prices.

                    Knowledge-base context:
                    {context}
                    """,
                ),
                ("human", "{question}"),
            ]
        )

        self.chain = self.prompt | self.llm

    def answer_question(self, question: str) -> dict:
        """Generate an answer grounded in retrieved documents."""

        documents = retrieve_documents(
            question,
            top_k=3,
        )

        if not documents:
            return {
                "answer": UNKNOWN_ANSWER,
                "known": False,
                "requires_human": True,
                "sources": [],
            }

        context = "\n\n".join(
            document.page_content
            for document in documents
        )

        response = self.chain.invoke(
            {
                "context": context,
                "question": question,
            }
        )

        content = response.content

        # Gemini may return content as a list of text blocks.
        if isinstance(content, list):
            answer = "".join(
                block.get("text", "")
                for block in content
                if isinstance(block, dict)
                and block.get("type") == "text"
            ).strip()
        else:
            answer = str(content).strip()

        if not answer or answer.upper() == "UNKNOWN":
            return {
                "answer": UNKNOWN_ANSWER,
                "known": False,
                "requires_human": True,
                "sources": [],
            }

        return {
            "answer": answer,
            "known": True,
            "requires_human": False,
            "sources": list(
                dict.fromkeys(
                    document.metadata["source"]
                    for document in documents
                )
            ),
        }


rag_answer_generator = RAGAnswerGenerator()
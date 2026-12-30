
from datetime import datetime, timezone

from app.database.mongodb import get_mongo_db


class MongoPersistenceService:

    def __init__(self):
        self.db = get_mongo_db()

        self.call_transcripts = self.db["call_transcripts"]
        self.extracted_details = self.db["extracted_details"]
        self.agent_decision_logs = self.db["agent_decision_logs"]

    @staticmethod
    def _timestamp():
        return datetime.now(timezone.utc)

    def save_call_transcript(
        self,
        customer_id: int,
        visit_id: int,
        transcript: str,
    ):
        if not transcript:
            return None

        document = {
            "customer_id": customer_id,
            "visit_id": visit_id,
            "transcript": transcript,
            "created_at": self._timestamp(),
        }

        return self.call_transcripts.insert_one(document)

    def save_extracted_details(
        self,
        customer_id: int,
        visit_id: int,
        details: dict,
    ):
        if not details:
            return None

        document = {
            "customer_id": customer_id,
            "visit_id": visit_id,
            "details": details,
            "created_at": self._timestamp(),
        }

        return self.extracted_details.insert_one(document)

    def save_decision_log(
        self,
        customer_id: int,
        visit_id: int,
        decision,
        requires_human: bool = False,
        human_reason: str | None = None,
    ):
        if hasattr(decision, "model_dump"):
            decision = decision.model_dump(mode="json")

        document = {
            "customer_id": customer_id,
            "visit_id": visit_id,
            "decision": decision,
            "requires_human": requires_human,
            "human_reason": human_reason,
            "created_at": self._timestamp(),
        }

        return self.agent_decision_logs.insert_one(document)


mongo_persistence = MongoPersistenceService()

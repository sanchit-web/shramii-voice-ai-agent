
from typing import Any


class DetailAgent:
    """
    Manages multi-turn appointment detail collection.
    """

    REQUIRED_FIELDS = {
        "appliance_type": "Which appliance needs servicing?",
        "problem_description": "Could you describe the appliance problem?",
        "landmark": "Could you share a nearby landmark?",
        "preferred_time": "What time slot would you prefer?",
    }

    SAFETY_KEYWORDS = [
        "burning smell",
        "smell of burning",
        "smells like something is burning",
        "something is burning",
        "burning",
        "smoke",
        "sparking",
        "electric shock",
        "fire",
        "जलने की गंध",
        "धुआं",
        "चिंगारी",
        "आग",
        "करंट",
    ]

    def detect_safety_issue(self, message: str) -> bool:
        normalized_message = message.lower().strip()

        return any(
            keyword in normalized_message
            for keyword in self.SAFETY_KEYWORDS
        )

    def get_missing_fields(
        self,
        extracted_details: dict[str, Any],
    ) -> list[str]:
        missing = []

        for field in self.REQUIRED_FIELDS:
            value = extracted_details.get(field)

            if value is None:
                missing.append(field)
            elif isinstance(value, str) and not value.strip():
                missing.append(field)

        return missing

    def get_next_question(
        self,
        extracted_details: dict[str, Any],
    ) -> str | None:
        missing = self.get_missing_fields(extracted_details)

        if not missing:
            return None

        return self.REQUIRED_FIELDS[missing[0]]

    def merge_details(
        self,
        existing_details: dict[str, Any],
        new_details: dict[str, Any],
    ) -> dict[str, Any]:
        merged = existing_details.copy()

        for field in self.REQUIRED_FIELDS:
            new_value = new_details.get(field)

            if new_value is None:
                continue

            if isinstance(new_value, str) and not new_value.strip():
                continue

            merged[field] = new_value

        return merged

    def process_turn(
        self,
        existing_details: dict[str, Any],
        new_details: dict[str, Any],
    ) -> dict[str, Any]:
        updated_details = self.merge_details(
            existing_details,
            new_details,
        )

        missing_fields = self.get_missing_fields(updated_details)

        return {
            "collected_details": updated_details,
            "missing_fields": missing_fields,
            "next_question": self.get_next_question(updated_details),
            "is_complete": len(missing_fields) == 0,
        }

    def is_collection_complete(
        self,
        extracted_details: dict[str, Any],
    ) -> bool:
        return not self.get_missing_fields(extracted_details)


detail_agent = DetailAgent()

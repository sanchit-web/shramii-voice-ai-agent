from typing import Any


class DetailAgent:
    """
    Manages multi-turn appointment detail collection.

    Receives structured information, preserves previously
    collected details, and asks for missing information.
    """

    REQUIRED_FIELDS = {
        "appliance_type": "Which appliance needs servicing?",
        "problem_description": "Could you describe the appliance problem?",
        "landmark": "Could you share a nearby landmark?",
        "preferred_time": "What time slot would you prefer?",
    }

    def get_missing_fields(
        self,
        extracted_details: dict[str, Any],
    ) -> list[str]:
        """Identify appointment details that are still missing."""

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
        """Ask for the next missing appointment detail."""

        missing = self.get_missing_fields(extracted_details)

        if not missing:
            return None

        return self.REQUIRED_FIELDS[missing[0]]

    def merge_details(
        self,
        existing_details: dict[str, Any],
        new_details: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Merge newly collected details without erasing
        previously collected information with empty values.
        """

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
        """
        Process one conversation turn and determine
        whether another question is required.
        """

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
        """Check whether all required details are available."""

        return not self.get_missing_fields(extracted_details)


detail_agent = DetailAgent()

from typing import Any


class DetailAgent:
    """
    Manages follow-up conversations for appointment details.

    Accepts Hindi or English text and identifies which details
    still need to be collected. Structured extraction is handled
    separately in M9.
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
        """Return a question for the next missing detail."""

        missing = self.get_missing_fields(extracted_details)

        if not missing:
            return None

        return self.REQUIRED_FIELDS[missing[0]]

    def is_collection_complete(
        self,
        extracted_details: dict[str, Any],
    ) -> bool:
        """Check whether all required details are available."""

        return not self.get_missing_fields(extracted_details)


detail_agent = DetailAgent()

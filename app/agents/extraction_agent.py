
from typing import Any

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate

from app.core.config import get_settings
from app.schemas.appointment import ApplianceType
from app.schemas.extraction import ExtractedAppointmentDetails


class ExtractionAgent:
    """Extracts and validates appointment details from customer messages."""

    REQUIRED_FIELDS = (
        "appliance_type",
        "problem_description",
        "landmark",
        "preferred_time",
    )

    def __init__(self):
        settings = get_settings()

        self.llm = ChatGoogleGenerativeAI(
            model="gemini-3.5-flash-lite",
            google_api_key=settings.google_api_key,
        )

        self.structured_llm = self.llm.with_structured_output(
            ExtractedAppointmentDetails
        )

        self.prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """
                    You are an appointment detail extraction assistant
                    for an appliance repair service.

                    Understand English, Hindi and Hinglish.

                    Extract:
                    1. appliance_type
                    2. problem_description
                    3. landmark
                    4. preferred_time

                    Rules:
                    - Extract only information explicitly provided.
                    - Never invent missing information.
                    - Supported appliances: AC, Refrigerator,
                      Washing Machine, Microwave, Other.
                    - Mark vague or uncertain information as ambiguous.
                    - Detect contradictory information.
                    - Do not treat uncertain statements as confirmed.
                    - Consider previously collected information.
                    - If the customer corrects an earlier statement,
                      preserve the corrected value but flag the conflict.
                    - Return structured output only.
                    """,
                ),
                (
                    "human",
                    """
                    Customer message:
                    {customer_message}

                    Previously collected details:
                    {existing_details}
                    """,
                ),
            ]
        )

        self.chain = self.prompt | self.structured_llm

    @staticmethod
    def _normalise(value: Any) -> Any:
        """Normalise values for reliable comparison."""

        if isinstance(value, ApplianceType):
            return value.value.strip().lower()

        if isinstance(value, str):
            return value.strip().lower()

        return value

    def _validate_existing_conflicts(
        self,
        extracted: ExtractedAppointmentDetails,
        existing_details: dict[str, Any],
    ) -> ExtractedAppointmentDetails:
        """Detect contradictions between old and newly extracted values."""

        conflicts = []

        for field in self.REQUIRED_FIELDS:
            old_value = existing_details.get(field)
            new_value = getattr(extracted, field)

            if old_value is None or new_value is None:
                continue

            old_value = self._normalise(old_value)
            new_value = self._normalise(new_value)

            if old_value and new_value and old_value != new_value:
                conflicts.append(
                    f"{field}: previous value '{old_value}', "
                    f"new value '{new_value}'"
                )

        if conflicts:
            extracted.has_conflicting_information = True

            conflict_text = "; ".join(conflicts)

            if extracted.conflict_reason:
                extracted.conflict_reason += " " + conflict_text
            else:
                extracted.conflict_reason = conflict_text

        return extracted

    def _recalculate_missing_fields(
        self,
        extracted: ExtractedAppointmentDetails,
    ) -> ExtractedAppointmentDetails:
        """Calculate missing fields from actual extracted values."""

        missing = []

        for field in self.REQUIRED_FIELDS:
            value = getattr(extracted, field)

            if value is None:
                missing.append(field)
            elif isinstance(value, str) and not value.strip():
                missing.append(field)

        extracted.missing_fields = missing

        return extracted

    def extract_details(
        self,
        customer_message: str,
        existing_details: dict[str, Any] | None = None,
    ) -> ExtractedAppointmentDetails:
        """Extract, validate and return appointment information."""

        if not customer_message or not customer_message.strip():
            raise ValueError("Customer message cannot be empty.")

        existing_details = existing_details or {}

        result = self.chain.invoke(
            {
                "customer_message": customer_message,
                "existing_details": existing_details,
            }
        )

        result = self._validate_existing_conflicts(
            result,
            existing_details,
        )

        result = self._recalculate_missing_fields(result)

        return result


extraction_agent = ExtractionAgent

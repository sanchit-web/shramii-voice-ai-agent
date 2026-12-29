
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.appointment import ApplianceType


class ExtractedAppointmentDetails(BaseModel):
    """Structured information extracted from customer responses."""

    model_config = ConfigDict(extra="forbid")

    appliance_type: ApplianceType | None = None

    problem_description: str | None = Field(
        default=None,
        max_length=500,
    )

    landmark: str | None = Field(
        default=None,
        max_length=200,
    )

    preferred_time: str | None = Field(
        default=None,
        max_length=100,
    )

    missing_fields: list[str] = Field(default_factory=list)

    is_ambiguous: bool = False

    ambiguity_reason: str | None = None

    has_conflicting_information: bool = False

    conflict_reason: str | None = None

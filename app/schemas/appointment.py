
from datetime import date, time
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ApplianceType(str, Enum):
    AC = "AC"
    REFRIGERATOR = "Refrigerator"
    WASHING_MACHINE = "Washing Machine"
    MICROWAVE = "Microwave"
    OTHER = "Other"


class AppointmentStatus(str, Enum):
    SCHEDULED = "scheduled"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    RESCHEDULED = "rescheduled"
    PENDING = "pending"
    HUMAN_REVIEW = "human_review"


class AppointmentDetails(BaseModel):
    """Validated service and appointment details."""

    model_config = ConfigDict(extra="forbid")

    customer_id: int = Field(gt=0)
    visit_id: int | None = Field(default=None, gt=0)

    appliance_type: ApplianceType
    problem_description: str = Field(min_length=3, max_length=500)

    landmark: str | None = Field(default=None, max_length=200)

    preferred_date: date | None = None
    preferred_time: str | None = Field(default=None, max_length=100)

    preferred_start_time: time | None = None
    preferred_end_time: time | None = None

    status: AppointmentStatus = AppointmentStatus.PENDING

    @field_validator("problem_description")
    @classmethod
    def validate_problem_description(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Problem description cannot be empty.")

        return value

    @field_validator("landmark", "preferred_time")
    @classmethod
    def clean_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()
        return value or None

    @field_validator("preferred_end_time")
    @classmethod
    def validate_time_range(
        cls,
        end_time: time | None,
        info,
    ) -> time | None:
        start_time = info.data.get("preferred_start_time")

        if start_time and end_time and end_time <= start_time:
            raise ValueError(
                "Preferred end time must be later than start time."
            )

        return end_time

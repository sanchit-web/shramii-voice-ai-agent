
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from app.schemas.call import CallInput


class WorkflowRequest(BaseModel):
    """Request payload for executing the Shramii AI workflow."""

    model_config = ConfigDict(extra="forbid")

    customer_id: int = Field(gt=0)
    visit_id: int = Field(gt=0)

    call_input: CallInput | None = None

    customer_message: str | None = Field(
        default=None,
        max_length=2000,
    )

    question: str | None = Field(
        default=None,
        max_length=1000,
    )

    call_transcript: str | None = Field(
        default=None,
        max_length=5000,
    )

    @model_validator(mode="after")
    def validate_workflow_request(self):

        # At least one workflow input is required.
        if not any([
            self.call_input,
            self.customer_message and self.customer_message.strip(),
            self.question and self.question.strip(),
        ]):
            raise ValueError(
                "At least one of call_input, customer_message, "
                "or question must be provided."
            )

        # Nested call IDs must match the main request IDs.
        if self.call_input is not None:

            if self.call_input.customer_id != self.customer_id:
                raise ValueError(
                    "call_input.customer_id must match customer_id."
                )

            if self.call_input.visit_id != self.visit_id:
                raise ValueError(
                    "call_input.visit_id must match visit_id."
                )

        return self

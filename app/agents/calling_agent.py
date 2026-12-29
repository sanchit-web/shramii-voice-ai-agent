
from app.schemas.call import (
    CallAction,
    CallInput,
    CallOutcome,
    CallStatus,
)


class CallingAgent:
    """Interprets outbound call responses from customers."""

    MAX_ATTEMPTS = 3

    def process_response(self, call: CallInput) -> CallOutcome:
        """
        Convert a customer's keypad response into a structured outcome.
        """

        # Case 1: Customer did not answer.
        if call.status == CallStatus.NO_ANSWER:
            return CallOutcome(
                customer_id=call.customer_id,
                visit_id=call.visit_id,
                status=CallStatus.NO_ANSWER,
                action=CallAction.NO_RESPONSE,
                retry_required=call.attempt_number < self.MAX_ATTEMPTS,
                message="Customer did not answer the call.",
            )

        # Case 2: Call failed.
        if call.status == CallStatus.FAILED:
            return CallOutcome(
                customer_id=call.customer_id,
                visit_id=call.visit_id,
                status=CallStatus.FAILED,
                action=CallAction.NO_RESPONSE,
                retry_required=call.attempt_number < self.MAX_ATTEMPTS,
                message="Call failed. A retry may be attempted.",
            )

        # Case 3: Customer answered but did not press a valid key.
        response_mapping = {
            "1": CallAction.CONFIRM,
            "2": CallAction.CANCEL,
            "3": CallAction.RESCHEDULE,
        }

        action = response_mapping.get(call.response_key)

        if action is None:
            return CallOutcome(
                customer_id=call.customer_id,
                visit_id=call.visit_id,
                status=CallStatus.ANSWERED,
                action=CallAction.INVALID,
                retry_required=call.attempt_number < self.MAX_ATTEMPTS,
                message="Invalid response. Please press 1, 2, or 3.",
            )

        # Case 4: Valid keypad response.
        messages = {
            CallAction.CONFIRM: "Customer confirmed the appointment.",
            CallAction.CANCEL: "Customer requested appointment cancellation.",
            CallAction.RESCHEDULE: "Customer requested rescheduling.",
        }

        return CallOutcome(
            customer_id=call.customer_id,
            visit_id=call.visit_id,
            status=CallStatus.ANSWERED,
            action=action,
            retry_required=False,
            message=messages[action],
        )


# Reusable agent instance.
calling_agent = CallingAgent()

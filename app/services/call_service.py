from sqlalchemy.orm import Session

from app.database.models import CallResponse, Customer
from app.schemas.call import CallInput, CallOutcome


class CallService:
    """Handles outbound call persistence and customer call preferences."""

    def save_call_response(
        self,
        db: Session,
        call_input: CallInput,
        outcome: CallOutcome,
    ) -> CallResponse:
        """Save every outbound call attempt and its outcome."""

        call_record = CallResponse(
            customer_id=call_input.customer_id,
            visit_id=call_input.visit_id,
            call_status=outcome.status.value,
            response_key=call_input.response_key,
            response_text=outcome.message,
            attempt_number=call_input.attempt_number,
        )

        try:
            db.add(call_record)
            db.commit()
            db.refresh(call_record)
            return call_record
        except Exception:
            db.rollback()
            raise

    def mark_do_not_call(
        self,
        db: Session,
        customer_id: int,
    ) -> bool:
        """Prevent future outbound calls to a customer."""

        customer = db.get(Customer, customer_id)

        if customer is None:
            return False

        customer.do_not_call = True
        db.commit()

        return True

    def can_initiate_call(
        self,
        db: Session,
        customer_id: int,
    ) -> bool:
        """Check whether outbound calling is permitted."""

        customer = db.get(Customer, customer_id)

        if customer is None:
            return False

        return not customer.do_not_call


call_service = CallService()
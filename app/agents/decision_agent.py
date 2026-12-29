
from datetime import date, datetime, time, timedelta

from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.database.models import (
    AppointmentSchedule,
    Customer,
    Technician,
    TechnicianAvailability,
    Visit,
    WaitingList,
)
from app.schemas.appointment import AppointmentDetails
from app.schemas.decision import (
    AgentDecision,
    DecisionAction,
    EscalationReason,
)


class DecisionAgent:
    """Handles appointment decisions and scheduling operations."""

    @staticmethod
    def _preference_matches(
        preferred_time: str | None,
        slot_start: time,
    ) -> bool:
        """Check whether a slot matches the customer's time preference."""

        preference = (preferred_time or "flexible").strip().lower()

        if preference in {"flexible", "any", "anytime"}:
            return True

        if preference in {"morning", "am"}:
            return time(9, 0) <= slot_start < time(12, 0)

        if preference in {"afternoon", "after lunch", "post lunch", "pm"}:
            return time(12, 0) <= slot_start < time(17, 0)

        return False

    def _allocate_waiting_list(
        self,
        db: Session,
        scheduled_date: date,
        start_time: time,
        end_time: time,
        technician_id: int,
    ) -> str | None:
        """Assign a released slot to the highest-priority eligible customer."""

        technician = (
            db.query(Technician)
            .filter(
                Technician.id == technician_id,
                Technician.is_active.is_(True),
            )
            .first()
        )

        if technician is None:
            return None

        availability = (
            db.query(TechnicianAvailability)
            .filter(
                TechnicianAvailability.technician_id == technician_id,
                TechnicianAvailability.available_date == scheduled_date,
                TechnicianAvailability.is_available.is_(True),
                TechnicianAvailability.start_time <= start_time,
                TechnicianAvailability.end_time >= end_time,
            )
            .first()
        )

        if availability is None:
            return None

        waiting_entries = (
            db.query(WaitingList)
            .filter(WaitingList.status == "waiting")
            .order_by(
                WaitingList.priority.asc(),
                WaitingList.id.asc(),
            )
            .with_for_update()
            .all()
        )

        for entry in waiting_entries:
            if (
                entry.preferred_date is not None
                and entry.preferred_date != scheduled_date
            ):
                continue

            if not self._preference_matches(
                entry.preferred_time,
                start_time,
            ):
                continue

            customer = (
                db.query(Customer)
                .filter(Customer.id == entry.customer_id)
                .first()
            )

            if customer is None:
                continue

            try:
                with db.begin_nested():
                    new_visit = Visit(
                        customer_id=entry.customer_id,
                        technician_id=technician_id,
                        scheduled_date=scheduled_date,
                        start_time=start_time,
                        end_time=end_time,
                        appliance_type=entry.appliance_type,
                        problem_description=entry.problem_description,
                        status="scheduled",
                    )

                    db.add(new_visit)
                    db.flush()

                    new_schedule = AppointmentSchedule(
                        visit_id=new_visit.id,
                        technician_id=technician_id,
                        scheduled_date=scheduled_date,
                        start_time=start_time,
                        end_time=end_time,
                        assignment_reason=(
                            "Assigned to the highest-priority eligible "
                            "waiting-list customer after cancellation."
                        ),
                        status="assigned",
                    )

                    db.add(new_schedule)
                    db.flush()

                    entry.status = "assigned"

                db.commit()

                return (
                    f"Waiting-list customer {entry.customer_id} "
                    f"was assigned to new visit {new_visit.id}."
                )

            except IntegrityError:
                continue

        return None

    def confirm_appointment(
        self,
        db: Session,
        customer_id: int,
        visit_id: int,
    ) -> AgentDecision:
        """Confirm an existing appointment without changing its slot."""

        visit = (
            db.query(Visit)
            .filter(
                Visit.id == visit_id,
                Visit.customer_id == customer_id,
            )
            .with_for_update()
            .first()
        )

        if visit is None:
            return AgentDecision(
                customer_id=customer_id,
                visit_id=visit_id,
                action=DecisionAction.HUMAN_HANDOFF,
                reason="Appointment could not be found for this customer.",
                escalation_reason=EscalationReason.OTHER,
                requires_human=True,
            )

        if visit.status != "scheduled":
            return AgentDecision(
                customer_id=customer_id,
                visit_id=visit_id,
                action=DecisionAction.HUMAN_HANDOFF,
                reason=(
                    f"Appointment cannot be confirmed because "
                    f"its current status is '{visit.status}'."
                ),
                escalation_reason=EscalationReason.BOOKING_CONFLICT,
                requires_human=True,
            )

        schedule = (
            db.query(AppointmentSchedule)
            .filter(
                AppointmentSchedule.visit_id == visit_id,
                AppointmentSchedule.status == "assigned",
            )
            .with_for_update()
            .first()
        )

        if schedule is None:
            return AgentDecision(
                customer_id=customer_id,
                visit_id=visit_id,
                action=DecisionAction.HUMAN_HANDOFF,
                reason="No active technician assignment exists for this visit.",
                escalation_reason=EscalationReason.BOOKING_CONFLICT,
                requires_human=True,
            )

        return AgentDecision(
            customer_id=customer_id,
            visit_id=visit_id,
            action=DecisionAction.CONFIRM,
            reason=(
                "Customer confirmed the existing appointment; "
                "technician and time slot remain unchanged."
            ),
            escalation_reason=EscalationReason.NONE,
            requires_human=False,
            technician_id=schedule.technician_id,
            scheduled_date=schedule.scheduled_date.isoformat(),
            start_time=schedule.start_time.strftime("%H:%M"),
            end_time=schedule.end_time.strftime("%H:%M"),
        )

    def cancel_appointment(
        self,
        db: Session,
        customer_id: int,
        visit_id: int,
    ) -> AgentDecision:
        """Cancel an appointment, release its slot and fill it if possible."""

        visit = (
            db.query(Visit)
            .filter(
                Visit.id == visit_id,
                Visit.customer_id == customer_id,
            )
            .with_for_update()
            .first()
        )

        if visit is None:
            return AgentDecision(
                customer_id=customer_id,
                visit_id=visit_id,
                action=DecisionAction.HUMAN_HANDOFF,
                reason="Appointment could not be found for this customer.",
                escalation_reason=EscalationReason.OTHER,
                requires_human=True,
            )

        if visit.status != "scheduled":
            return AgentDecision(
                customer_id=customer_id,
                visit_id=visit_id,
                action=DecisionAction.HUMAN_HANDOFF,
                reason=(
                    f"Appointment cannot be cancelled because "
                    f"its current status is '{visit.status}'."
                ),
                escalation_reason=EscalationReason.BOOKING_CONFLICT,
                requires_human=True,
            )

        schedule = (
            db.query(AppointmentSchedule)
            .filter(
                AppointmentSchedule.visit_id == visit_id,
                AppointmentSchedule.status == "assigned",
            )
            .with_for_update()
            .first()
        )

        if schedule is None:
            return AgentDecision(
                customer_id=customer_id,
                visit_id=visit_id,
                action=DecisionAction.HUMAN_HANDOFF,
                reason="No active technician assignment exists for this visit.",
                escalation_reason=EscalationReason.BOOKING_CONFLICT,
                requires_human=True,
            )

        released_date = schedule.scheduled_date
        released_start = schedule.start_time
        released_end = schedule.end_time
        released_technician = schedule.technician_id

        schedule.status = "cancelled"
        visit.status = "cancelled"

        db.commit()

        allocation_result = self._allocate_waiting_list(
            db=db,
            scheduled_date=released_date,
            start_time=released_start,
            end_time=released_end,
            technician_id=released_technician,
        )

        reason = (
            "Appointment cancelled successfully and the technician "
            "time slot has been released."
        )

        if allocation_result:
            reason += f" {allocation_result}"
        else:
            reason += " No eligible waiting-list customer could be assigned."

        return AgentDecision(
            customer_id=customer_id,
            visit_id=visit_id,
            action=DecisionAction.CANCEL,
            reason=reason,
            escalation_reason=EscalationReason.NONE,
            requires_human=False,
            technician_id=released_technician,
            scheduled_date=released_date.isoformat(),
            start_time=released_start.strftime("%H:%M"),
            end_time=released_end.strftime("%H:%M"),
        )

    def reschedule_appointment(
        self,
        db: Session,
        details: AppointmentDetails,
    ) -> AgentDecision:
        """
        Find and assign an alternative appointment slot.

        The original appointment is retained if no alternative is found.
        """

        visit = (
            db.query(Visit)
            .filter(
                Visit.id == details.visit_id,
                Visit.customer_id == details.customer_id,
            )
            .with_for_update()
            .first()
        )

        if visit is None:
            return AgentDecision(
                customer_id=details.customer_id,
                visit_id=details.visit_id,
                action=DecisionAction.HUMAN_HANDOFF,
                reason="Appointment could not be found for this customer.",
                escalation_reason=EscalationReason.OTHER,
                requires_human=True,
            )

        if visit.status != "scheduled":
            return AgentDecision(
                customer_id=details.customer_id,
                visit_id=visit.id,
                action=DecisionAction.HUMAN_HANDOFF,
                reason=(
                    f"Appointment cannot be rescheduled because "
                    f"its current status is '{visit.status}'."
                ),
                escalation_reason=EscalationReason.BOOKING_CONFLICT,
                requires_human=True,
            )

        current_schedule = (
            db.query(AppointmentSchedule)
            .filter(
                AppointmentSchedule.visit_id == visit.id,
                AppointmentSchedule.status == "assigned",
            )
            .with_for_update()
            .first()
        )

        if current_schedule is None:
            return AgentDecision(
                customer_id=details.customer_id,
                visit_id=visit.id,
                action=DecisionAction.HUMAN_HANDOFF,
                reason="No active technician assignment exists for this visit.",
                escalation_reason=EscalationReason.BOOKING_CONFLICT,
                requires_human=True,
            )

        target_date = details.preferred_date or current_schedule.scheduled_date

        duration = (
            datetime.combine(date.min, current_schedule.end_time)
            - datetime.combine(date.min, current_schedule.start_time)
        )

        if duration <= timedelta(0):
            return AgentDecision(
                customer_id=details.customer_id,
                visit_id=visit.id,
                action=DecisionAction.HUMAN_HANDOFF,
                reason="The existing appointment has an invalid duration.",
                escalation_reason=EscalationReason.BOOKING_CONFLICT,
                requires_human=True,
            )

        requested_start = details.preferred_start_time
        requested_end = details.preferred_end_time

        if requested_start and requested_end:
            requested_duration = (
                datetime.combine(date.min, requested_end)
                - datetime.combine(date.min, requested_start)
            )

            if requested_duration != duration:
                return AgentDecision(
                    customer_id=details.customer_id,
                    visit_id=visit.id,
                    action=DecisionAction.HUMAN_HANDOFF,
                    reason=(
                        "The requested time range does not match the "
                        "existing appointment duration."
                    ),
                    escalation_reason=EscalationReason.AMBIGUOUS_INPUT,
                    requires_human=True,
                )

        elif requested_end and not requested_start:
            return AgentDecision(
                customer_id=details.customer_id,
                visit_id=visit.id,
                action=DecisionAction.HUMAN_HANDOFF,
                reason="A preferred start time is required with the end time.",
                escalation_reason=EscalationReason.AMBIGUOUS_INPUT,
                requires_human=True,
            )

        # Build candidate start times in 30-minute increments.
        candidates = []

        availability_records = (
            db.query(TechnicianAvailability)
            .join(
                Technician,
                Technician.id == TechnicianAvailability.technician_id,
            )
            .filter(
                TechnicianAvailability.available_date == target_date,
                TechnicianAvailability.is_available.is_(True),
                Technician.is_active.is_(True),
            )
            .order_by(
                TechnicianAvailability.start_time,
                TechnicianAvailability.technician_id,
            )
            .all()
        )

        for availability in availability_records:
            if requested_start:
                candidate_starts = [requested_start]
            else:
                candidate_starts = []
                current = datetime.combine(
                    target_date,
                    availability.start_time,
                )
                availability_end = datetime.combine(
                    target_date,
                    availability.end_time,
                )

                while current + duration <= availability_end:
                    candidate_starts.append(current.time())
                    current += timedelta(minutes=30)

            for candidate_start in candidate_starts:
                candidate_start_dt = datetime.combine(
                    target_date,
                    candidate_start,
                )
                candidate_end_dt = candidate_start_dt + duration
                candidate_end = candidate_end_dt.time()

                if (
                    candidate_start < availability.start_time
                    or candidate_end > availability.end_time
                ):
                    continue

                if requested_start and requested_end:
                    if candidate_end != requested_end:
                        continue

                if not self._preference_matches(
                    details.preferred_time,
                    candidate_start,
                ):
                    continue

                # Exclude the customer's current schedule when checking
                # conflicts, since it will be moved in this transaction.
                conflict = (
                    db.query(AppointmentSchedule)
                    .filter(
                        AppointmentSchedule.technician_id
                        == availability.technician_id,
                        AppointmentSchedule.scheduled_date == target_date,
                        AppointmentSchedule.status == "assigned",
                        AppointmentSchedule.id != current_schedule.id,
                        AppointmentSchedule.start_time < candidate_end,
                        AppointmentSchedule.end_time > candidate_start,
                    )
                    .first()
                )

                if conflict is not None:
                    continue

                # Do not offer the exact same appointment slot.
                if (
                    availability.technician_id == current_schedule.technician_id
                    and target_date == current_schedule.scheduled_date
                    and candidate_start == current_schedule.start_time
                ):
                    continue

                candidates.append(
                    (
                        candidate_start,
                        availability.technician_id,
                        candidate_end,
                    )
                )

        candidates.sort(key=lambda item: (item[0], item[1]))

        if not candidates:
            return AgentDecision(
                customer_id=details.customer_id,
                visit_id=visit.id,
                action=DecisionAction.HUMAN_HANDOFF,
                reason=(
                    "No available technician slot matches the requested "
                    "rescheduling preference; the original appointment "
                    "has been retained."
                ),
                escalation_reason=EscalationReason.NO_AVAILABLE_SLOT,
                requires_human=True,
            )

        for candidate_start, technician_id, candidate_end in candidates:
            try:
                current_schedule.technician_id = technician_id
                current_schedule.scheduled_date = target_date
                current_schedule.start_time = candidate_start
                current_schedule.end_time = candidate_end
                current_schedule.assignment_reason = (
                    "Rescheduled according to the customer's "
                    "requested date and time preference."
                )

                visit.technician_id = technician_id
                visit.scheduled_date = target_date
                visit.start_time = candidate_start
                visit.end_time = candidate_end

                db.commit()

                return AgentDecision(
                    customer_id=details.customer_id,
                    visit_id=visit.id,
                    action=DecisionAction.RESCHEDULE,
                    reason=(
                        "Appointment successfully rescheduled to an "
                        "available technician slot matching the customer's "
                        "preference."
                    ),
                    escalation_reason=EscalationReason.NONE,
                    requires_human=False,
                    technician_id=technician_id,
                    scheduled_date=target_date.isoformat(),
                    start_time=candidate_start.strftime("%H:%M"),
                    end_time=candidate_end.strftime("%H:%M"),
                )

            except DBAPIError as exc:
                original_error = exc.orig
                error_code = getattr(original_error, "sqlstate", None)

                db.rollback()

                # Retry only PostgreSQL exclusion-constraint conflicts.
                if error_code != "23P01":
                    raise

                # Reload the original records after rollback before
                # trying another candidate.
                visit = (
                    db.query(Visit)
                    .filter(
                        Visit.id == details.visit_id,
                        Visit.customer_id == details.customer_id,
                    )
                    .with_for_update()
                    .first()
                )

                current_schedule = (
                    db.query(AppointmentSchedule)
                    .filter(
                        AppointmentSchedule.visit_id == details.visit_id,
                        AppointmentSchedule.status == "assigned",
                    )
                    .with_for_update()
                    .first()
                )

                if visit is None or current_schedule is None:
                    break

        return AgentDecision(
            customer_id=details.customer_id,
            visit_id=details.visit_id,
            action=DecisionAction.HUMAN_HANDOFF,
            reason=(
                "Available slots could not be safely assigned because "
                "of a booking conflict; the original appointment "
                "has been retained."
            ),
            escalation_reason=EscalationReason.BOOKING_CONFLICT,
            requires_human=True,
        )

    def get_next_day_schedule(
        self,
        db: Session,
        scheduled_date: date | None = None,
    ) -> dict:
        """
        Retrieve the next-day appointment schedule grouped by technician.

        Only actively assigned appointments are included.
        Each appointment contains customer, appliance, time and reason.
        """

        if scheduled_date is None:
            scheduled_date = date.today() + timedelta(days=1)

        schedules = (
            db.query(AppointmentSchedule, Visit, Customer, Technician)
            .join(
                Visit,
                Visit.id == AppointmentSchedule.visit_id,
            )
            .join(
                Customer,
                Customer.id == Visit.customer_id,
            )
            .join(
                Technician,
                Technician.id == AppointmentSchedule.technician_id,
            )
            .filter(
                AppointmentSchedule.scheduled_date == scheduled_date,
                AppointmentSchedule.status == "assigned",
                Visit.status == "scheduled",
                Technician.is_active.is_(True),
            )
            .order_by(
                Technician.id,
                AppointmentSchedule.start_time,
            )
            .all()
        )

        technician_schedules = {}

        for schedule, visit, customer, technician in schedules:
            technician_id = technician.id

            if technician_id not in technician_schedules:
                technician_schedules[technician_id] = {
                    "technician_id": technician_id,
                    "technician_name": technician.name,
                    "appointments": [],
                }

            technician_schedules[technician_id]["appointments"].append(
                {
                    "visit_id": visit.id,
                    "customer_id": customer.id,
                    "customer_name": customer.name,
                    "customer_phone": customer.phone,
                    "appliance_type": visit.appliance_type,
                    "problem_description": visit.problem_description,
                    "start_time": schedule.start_time.strftime("%H:%M"),
                    "end_time": schedule.end_time.strftime("%H:%M"),
                    "assignment_reason": schedule.assignment_reason,
                }
            )

        technician_list = list(technician_schedules.values())

        total_appointments = sum(
            len(technician["appointments"])
            for technician in technician_list
        )

        return {
            "scheduled_date": scheduled_date.isoformat(),
            "total_appointments": total_appointments,
            "total_technicians": len(technician_list),
            "technicians": technician_list,
        }

    def escalate_decision(
        self,
        customer_id: int,
        reason: EscalationReason,
        visit_id: int | None = None,
        context: str | None = None,
    ) -> AgentDecision:
        """
        Create a structured human-handoff decision for cases that
        cannot safely be resolved by automated scheduling rules.
        """

        escalation_messages = {
            EscalationReason.AMBIGUOUS_INPUT: (
                "Customer instructions are ambiguous and require "
                "human clarification."
            ),
            EscalationReason.CUSTOMER_UNAVAILABLE: (
                "Customer availability is uncertain and requires "
                "human follow-up."
            ),
            EscalationReason.SAFETY_RISK: (
                "Potential appliance safety hazard detected; "
                "immediate human intervention is required."
            ),
            EscalationReason.UNKNOWN_PRICE: (
                "Requested repair pricing is unavailable in the "
                "knowledge base and requires human verification."
            ),
            EscalationReason.NO_AVAILABLE_SLOT: (
                "No suitable technician slot is available; "
                "human scheduling assistance is required."
            ),
            EscalationReason.BOOKING_CONFLICT: (
                "Conflicting booking information requires "
                "human verification."
            ),
            EscalationReason.LOW_CONFIDENCE: (
                "The automated system cannot confidently process "
                "the customer request."
            ),
            EscalationReason.OTHER: (
                "The request requires manual review by a human agent."
            ),
        }

        if reason == EscalationReason.NONE:
            raise ValueError("Escalation reason cannot be NONE.")

        decision_reason = escalation_messages[reason]

        if context:
            decision_reason = f"{decision_reason} Context: {context}"

        return AgentDecision(
            customer_id=customer_id,
            visit_id=visit_id,
            action=DecisionAction.HUMAN_HANDOFF,
            reason=decision_reason,
            escalation_reason=reason,
            requires_human=True,
        )


decision_agent = DecisionAgent()

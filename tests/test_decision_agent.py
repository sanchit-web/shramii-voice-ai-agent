
from datetime import date, time, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.exc import DBAPIError

from app.agents.decision_agent import decision_agent
from app.database.models import (
    AppointmentSchedule,
    Customer,
    Technician,
    TechnicianAvailability,
    Visit,
    WaitingList,
)
from app.database.postgres import SessionLocal
from app.schemas.appointment import AppointmentDetails, ApplianceType
from app.schemas.decision import DecisionAction, EscalationReason


@pytest.fixture
def db():
    session = SessionLocal()
    created_customer_ids = []
    created_technician_ids = []

    try:
        suffix = uuid4().hex[:8]

        customer = Customer(
            name=f"Decision Test Customer {suffix}",
            phone=f"98{uuid4().int % 10**8:08d}",
            address="Test Address",
        )
        technician = Technician(
            name=f"Decision Test Technician {suffix}",
            phone=f"97{uuid4().int % 10**8:08d}",
        )

        session.add_all([customer, technician])
        session.flush()

        created_customer_ids.append(customer.id)
        created_technician_ids.append(technician.id)

        yield session, customer, technician

    finally:
        session.rollback()

        # Delete schedules belonging to this customer's visits first.
        for customer_id in created_customer_ids:
            visit_ids = (
                session.query(Visit.id)
                .filter(Visit.customer_id == customer_id)
                .subquery()
            )

            session.query(AppointmentSchedule).filter(
                AppointmentSchedule.visit_id.in_(visit_ids)
            ).delete(synchronize_session=False)

            session.query(WaitingList).filter(
                WaitingList.customer_id == customer_id
            ).delete(synchronize_session=False)

            session.query(Visit).filter(
                Visit.customer_id == customer_id
            ).delete(synchronize_session=False)

            session.query(Customer).filter(
                Customer.id == customer_id
            ).delete(synchronize_session=False)

        # Remove schedules and availability for test technicians.
        for technician_id in created_technician_ids:
            session.query(AppointmentSchedule).filter(
                AppointmentSchedule.technician_id == technician_id
            ).delete(synchronize_session=False)

            session.query(TechnicianAvailability).filter(
                TechnicianAvailability.technician_id == technician_id
            ).delete(synchronize_session=False)

            session.query(Technician).filter(
                Technician.id == technician_id
            ).delete(synchronize_session=False)

        session.commit()
        session.close()


def create_appointment(
    db,
    customer,
    technician,
    scheduled_date,
    start_time=time(9, 0),
    end_time=time(10, 0),
):
    visit = Visit(
        customer_id=customer.id,
        technician_id=technician.id,
        scheduled_date=scheduled_date,
        start_time=start_time,
        end_time=end_time,
        appliance_type="AC",
        problem_description="AC cooling problem",
        status="scheduled",
    )
    db.add(visit)
    db.flush()

    schedule = AppointmentSchedule(
        visit_id=visit.id,
        technician_id=technician.id,
        scheduled_date=scheduled_date,
        start_time=start_time,
        end_time=end_time,
        assignment_reason="Created for automated testing.",
        status="assigned",
    )
    db.add(schedule)
    db.commit()

    return visit, schedule


def create_availability(db, technician, scheduled_date):
    availability = TechnicianAvailability(
        technician_id=technician.id,
        available_date=scheduled_date,
        start_time=time(9, 0),
        end_time=time(17, 0),
        is_available=True,
    )
    db.add(availability)
    db.commit()


def test_confirm_appointment(db):
    session, customer, technician = db
    tomorrow = date.today() + timedelta(days=1)

    visit, _ = create_appointment(
        session, customer, technician, tomorrow
    )

    decision = decision_agent.confirm_appointment(
        session, customer.id, visit.id
    )

    assert decision.action == DecisionAction.CONFIRM
    assert decision.requires_human is False
    assert decision.technician_id == technician.id


def test_cancel_appointment_releases_slot(db):
    session, customer, technician = db
    tomorrow = date.today() + timedelta(days=1)

    visit, schedule = create_appointment(
        session, customer, technician, tomorrow
    )

    decision = decision_agent.cancel_appointment(
        session, customer.id, visit.id
    )

    session.refresh(visit)
    session.refresh(schedule)

    assert decision.action == DecisionAction.CANCEL
    assert visit.status == "cancelled"
    assert schedule.status == "cancelled"


def test_cancel_allocates_slot_to_waiting_customer(db):
    session, customer, technician = db
    tomorrow = date.today() + timedelta(days=1)

    # The allocator requires technician availability.
    create_availability(session, technician, tomorrow)

    visit, _ = create_appointment(
        session, customer, technician, tomorrow
    )

    waiting_customer = Customer(
        name=f"Waiting Test Customer {uuid4().hex[:8]}",
        phone=f"96{uuid4().int % 10**8:08d}",
        address="Waiting Test Address",
    )
    session.add(waiting_customer)
    session.flush()

    waiting_entry = WaitingList(
        customer_id=waiting_customer.id,
        appliance_type="AC",
        problem_description="AC service required",
        preferred_date=tomorrow,
        preferred_time="Morning",
        priority=1,
        status="waiting",
    )
    session.add(waiting_entry)
    session.commit()

    try:
        decision = decision_agent.cancel_appointment(
            session, customer.id, visit.id
        )

        session.refresh(waiting_entry)

        allocated_visit = (
            session.query(Visit)
            .filter(
                Visit.customer_id == waiting_customer.id,
                Visit.scheduled_date == tomorrow,
                Visit.status == "scheduled",
            )
            .first()
        )

        assert decision.action == DecisionAction.CANCEL
        assert waiting_entry.status == "assigned"
        assert allocated_visit is not None

    finally:
        session.rollback()

        waiting_visit_ids = (
            session.query(Visit.id)
            .filter(Visit.customer_id == waiting_customer.id)
            .subquery()
        )

        session.query(AppointmentSchedule).filter(
            AppointmentSchedule.visit_id.in_(waiting_visit_ids)
        ).delete(synchronize_session=False)

        session.query(Visit).filter(
            Visit.customer_id == waiting_customer.id
        ).delete(synchronize_session=False)

        session.query(WaitingList).filter(
            WaitingList.customer_id == waiting_customer.id
        ).delete(synchronize_session=False)

        session.query(Customer).filter(
            Customer.id == waiting_customer.id
        ).delete(synchronize_session=False)

        session.commit()


def test_reschedule_appointment(db):
    session, customer, technician = db
    tomorrow = date.today() + timedelta(days=1)

    visit, schedule = create_appointment(
        session, customer, technician, tomorrow
    )

    create_availability(session, technician, tomorrow)

    details = AppointmentDetails(
        customer_id=customer.id,
        visit_id=visit.id,
        appliance_type=ApplianceType.AC,
        problem_description="AC cooling problem",
        preferred_date=tomorrow,
        preferred_time="Morning",
        preferred_start_time=time(10, 0),
        preferred_end_time=time(11, 0),
    )

    decision = decision_agent.reschedule_appointment(
        session, details
    )

    session.refresh(schedule)

    assert decision.action == DecisionAction.RESCHEDULE
    assert decision.requires_human is False
    assert schedule.start_time == time(10, 0)
    assert schedule.end_time == time(11, 0)


def test_reschedule_without_available_slot_escalates(db):
    session, customer, technician = db
    tomorrow = date.today() + timedelta(days=1)

    visit, schedule = create_appointment(
        session, customer, technician, tomorrow
    )

    details = AppointmentDetails(
        customer_id=customer.id,
        visit_id=visit.id,
        appliance_type=ApplianceType.AC,
        problem_description="AC cooling problem",
        preferred_date=tomorrow + timedelta(days=1),
        preferred_time="Morning",
        preferred_start_time=time(10, 0),
        preferred_end_time=time(11, 0),
    )

    decision = decision_agent.reschedule_appointment(
        session, details
    )

    session.refresh(schedule)

    assert decision.action == DecisionAction.HUMAN_HANDOFF
    assert decision.escalation_reason == EscalationReason.NO_AVAILABLE_SLOT
    assert schedule.scheduled_date == tomorrow
    assert schedule.start_time == time(9, 0)


@pytest.mark.parametrize(
    "reason",
    [
        EscalationReason.AMBIGUOUS_INPUT,
        EscalationReason.CUSTOMER_UNAVAILABLE,
        EscalationReason.SAFETY_RISK,
        EscalationReason.UNKNOWN_PRICE,
        EscalationReason.NO_AVAILABLE_SLOT,
        EscalationReason.BOOKING_CONFLICT,
        EscalationReason.LOW_CONFIDENCE,
        EscalationReason.OTHER,
    ],
)
def test_escalation_reasons(reason):
    decision = decision_agent.escalate_decision(
        customer_id=1,
        reason=reason,
    )

    assert decision.action == DecisionAction.HUMAN_HANDOFF
    assert decision.escalation_reason == reason
    assert decision.requires_human is True


def test_next_day_schedule_generation(db):
    session, customer, technician = db
    tomorrow = date.today() + timedelta(days=1)

    visit, _ = create_appointment(
        session, customer, technician, tomorrow
    )

    result = decision_agent.get_next_day_schedule(
        session, tomorrow
    )

    assert result["scheduled_date"] == tomorrow.isoformat()
    assert result["total_appointments"] >= 1

    technician_result = next(
        item for item in result["technicians"]
        if item["technician_id"] == technician.id
    )

    assert any(
        item["visit_id"] == visit.id
        for item in technician_result["appointments"]
    )


def test_database_blocks_double_booking(db):
    session, customer, technician = db
    tomorrow = date.today() + timedelta(days=1)

    create_appointment(
        session,
        customer,
        technician,
        tomorrow,
        time(9, 0),
        time(10, 0),
    )

    second_customer = Customer(
        name=f"Second Booking Test {uuid4().hex[:8]}",
        phone=f"95{uuid4().int % 10**8:08d}",
        address="Test Address",
    )
    session.add(second_customer)
    session.flush()

    second_visit = Visit(
        customer_id=second_customer.id,
        technician_id=technician.id,
        scheduled_date=tomorrow,
        start_time=time(9, 30),
        end_time=time(10, 30),
        appliance_type="AC",
        problem_description="Another AC issue",
        status="scheduled",
    )
    session.add(second_visit)
    session.flush()

    conflicting_schedule = AppointmentSchedule(
        visit_id=second_visit.id,
        technician_id=technician.id,
        scheduled_date=tomorrow,
        start_time=time(9, 30),
        end_time=time(10, 30),
        assignment_reason="Intentional conflict test.",
        status="assigned",
    )
    session.add(conflicting_schedule)

    with pytest.raises(DBAPIError) as exc_info:
        session.commit()

    # PostgreSQL exclusion constraint violation.
    assert "23P01" in str(exc_info.value.orig)

    session.rollback()

    session.query(Visit).filter(
        Visit.customer_id == second_customer.id
    ).delete(synchronize_session=False)

    session.query(Customer).filter(
        Customer.id == second_customer.id
    ).delete(synchronize_session=False)

    session.commit()

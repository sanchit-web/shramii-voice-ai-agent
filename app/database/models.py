
from datetime import date, datetime, time

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Time,
    text,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.postgres import Base


class Customer(Base):
    """Stores customer information."""

    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    phone: Mapped[str] = mapped_column(
        String(20), unique=True, nullable=False, index=True
    )
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    do_not_call: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )


class Technician(Base):
    """Stores technician information."""

    __tablename__ = "technicians"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    phone: Mapped[str] = mapped_column(
        String(20), unique=True, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )


class TechnicianAvailability(Base):
    """Stores technician working hours for a particular date."""

    __tablename__ = "technician_availability"

    __table_args__ = (
        CheckConstraint(
            "end_time > start_time",
            name="ck_availability_valid_time_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    technician_id: Mapped[int] = mapped_column(
        ForeignKey("technicians.id"), nullable=False, index=True
    )
    available_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    is_available: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )


class Visit(Base):
    """Stores customer service appointments."""

    __tablename__ = "visits"

    __table_args__ = (
        CheckConstraint(
            "end_time > start_time",
            name="ck_visit_valid_time_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id"), nullable=False, index=True
    )
    technician_id: Mapped[int | None] = mapped_column(
        ForeignKey("technicians.id"), nullable=True, index=True
    )
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    appliance_type: Mapped[str] = mapped_column(String(100), nullable=False)
    problem_description: Mapped[str] = mapped_column(
        String(500), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(30), default="scheduled", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )


class WaitingList(Base):
    """Stores customers waiting for an available service appointment."""

    __tablename__ = "waiting_list"

    __table_args__ = (
        CheckConstraint(
            "priority >= 1",
            name="ck_waiting_list_valid_priority",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id"), nullable=False, index=True
    )
    appliance_type: Mapped[str] = mapped_column(String(100), nullable=False)
    problem_description: Mapped[str] = mapped_column(
        String(500), nullable=False
    )
    preferred_date: Mapped[date | None] = mapped_column(
        Date, nullable=True
    )
    preferred_time: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )
    priority: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(30), default="waiting", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )


class CallResponse(Base):
    """Stores outbound call attempts and customer responses."""

    __tablename__ = "call_responses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id"), nullable=False, index=True
    )
    visit_id: Mapped[int | None] = mapped_column(
        ForeignKey("visits.id"), nullable=True, index=True
    )
    call_status: Mapped[str] = mapped_column(
        String(30), nullable=False
    )
    response_key: Mapped[str | None] = mapped_column(
        String(10), nullable=True
    )
    response_text: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )
    attempt_number: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )


class AppointmentSchedule(Base):
    """Stores final technician appointment assignments."""

    __tablename__ = "appointment_schedule"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    visit_id: Mapped[int] = mapped_column(
        ForeignKey("visits.id"), nullable=False, unique=True, index=True
    )
    technician_id: Mapped[int] = mapped_column(
        ForeignKey("technicians.id"), nullable=False, index=True
    )
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    assignment_reason: Mapped[str] = mapped_column(
        String(500), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(30), default="assigned", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "end_time > start_time",
            name="ck_schedule_valid_time_range",
        ),
        ExcludeConstraint(
            ("technician_id", "="),
            (
                text(
                    "tsrange("
                    "scheduled_date + start_time, "
                    "scheduled_date + end_time, '[)'"
                    ")"
                ),
                "&&",
            ),
            name="ex_schedule_no_technician_overlap",
            using="gist",
            where=text("status = 'assigned'"),
        ),
    )

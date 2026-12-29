
from datetime import date, datetime, time, timedelta

from sqlalchemy.orm import Session

from app.database.models import (
    AppointmentSchedule,
    Customer,
    Technician,
    TechnicianAvailability,
    Visit,
    WaitingList,
)
from app.database.postgres import Base, engine


def seed_database():
    tomorrow = date.today() + timedelta(days=1)

    with Session(engine) as db:
        # Keep the script repeatable.
        if db.query(Customer).count() > 0:
            print("Database already contains seed data. Skipping.")
            return

        # 1. Create three technicians.
        technicians = [
            Technician(
                name="Amit Sharma",
                phone="9000000001",
                is_active=True,
            ),
            Technician(
                name="Rahul Verma",
                phone="9000000002",
                is_active=True,
            ),
            Technician(
                name="Neeraj Singh",
                phone="9000000003",
                is_active=True,
            ),
        ]

        db.add_all(technicians)
        db.flush()

        # 2. Create ten customers.
        customers = [
            Customer(
                name=f"Customer {i}",
                phone=f"91000000{i:02d}",
                address=f"Sector {i}, Greater Noida",
            )
            for i in range(1, 15)
        ]

        db.add_all(customers)
        db.flush()

        # 3. Define ten appointments.
        appointments = [
            ("AC", "AC cooling issue"),
            ("Refrigerator", "Not cooling properly"),
            ("Washing Machine", "Drum not spinning"),
            ("Microwave", "Not heating"),
            ("AC", "Water leakage"),
            ("Refrigerator", "Unusual noise"),
            ("Washing Machine", "Water drainage problem"),
            ("AC", "Compressor issue"),
            ("Microwave", "Display not working"),
            ("Refrigerator", "Door seal damaged"),
        ]

        time_slots = [
            (time(9, 0), time(10, 0)),
            (time(10, 0), time(11, 0)),
            (time(11, 0), time(12, 0)),
            (time(12, 0), time(13, 0)),
            (time(13, 0), time(14, 0)),
            (time(14, 0), time(15, 0)),
            (time(15, 0), time(16, 0)),
            (time(9, 0), time(10, 0)),
            (time(10, 0), time(11, 0)),
            (time(11, 0), time(12, 0)),
        ]

        visits = []

        for i, (appliance, problem) in enumerate(appointments):
            technician = technicians[i % 3]
            start, end = time_slots[i]

            visit = Visit(
                customer_id=customers[i].id,
                technician_id=technician.id,
                scheduled_date=tomorrow,
                start_time=start,
                end_time=end,
                appliance_type=appliance,
                problem_description=problem,
                status="scheduled",
            )

            visits.append(visit)

        db.add_all(visits)
        db.flush()

        # 4. Create corresponding initial schedule records.
        schedules = []

        for i, visit in enumerate(visits):
            technician = technicians[i % 3]

            schedules.append(
                AppointmentSchedule(
                    visit_id=visit.id,
                    technician_id=technician.id,
                    scheduled_date=tomorrow,
                    start_time=visit.start_time,
                    end_time=visit.end_time,
                    assignment_reason=(
                        "Initial appointment assignment based on "
                        "technician availability."
                    ),
                    status="assigned",
                )
            )

        db.add_all(schedules)

        # 5. Define technician working hours.
        availability = [
            TechnicianAvailability(
                technician_id=technician.id,
                available_date=tomorrow,
                start_time=time(9, 0),
                end_time=time(17, 0),
                is_available=True,
            )
            for technician in technicians
        ]

        db.add_all(availability)

        # 6. Create four waiting-list customers.
        waiting_entries = [
            WaitingList(
                customer_id=customers[10].id,
                appliance_type="AC",
                problem_description="AC not cooling",
                preferred_date=tomorrow,
                preferred_time="After lunch",
                priority=1,
                status="waiting",
            ),
            WaitingList(
                customer_id=customers[11].id,
                appliance_type="Refrigerator",
                problem_description="Refrigerator making noise",
                preferred_date=tomorrow,
                preferred_time="Morning",
                priority=2,
                status="waiting",
            ),
            WaitingList(
                customer_id=customers[12].id,
                appliance_type="Washing Machine",
                problem_description="Machine not draining",
                preferred_date=tomorrow,
                preferred_time="Flexible",
                priority=3,
                status="waiting",
            ),
            WaitingList(
                customer_id=customers[13].id,
                appliance_type="Microwave",
                problem_description="Microwave not heating",
                preferred_date=tomorrow,
                preferred_time="Afternoon",
                priority=4,
                status="waiting",
            ),
        ]

        db.add_all(waiting_entries)

        db.commit()

        print("Seed data created successfully!")
        print(f"Date: {tomorrow}")
        print(f"Technicians: {len(technicians)}")
        print(f"Customers: {len(customers)}")
        print(f"Visits: {len(visits)}")
        print(f"Waiting-list entries: {len(waiting_entries)}")


if __name__ == "__main__":
    seed_database()

import uuid

import pytest

from app.database.models import Customer
from app.database.postgres import SessionLocal
from app.services.call_service import call_service


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def customer(db):
    test_customer = Customer(
        name="DNC Test Customer",
        phone=f"+91{uuid.uuid4().int % 10**10:010d}",
        address="Test Address",
        do_not_call=False,
    )

    db.add(test_customer)
    db.commit()
    db.refresh(test_customer)

    yield test_customer

    db.delete(test_customer)
    db.commit()


def test_customer_can_receive_calls_before_opt_out(db, customer):
    assert call_service.can_initiate_call(db, customer.id) is True


def test_customer_can_opt_out(db, customer):
    result = call_service.mark_do_not_call(db, customer.id)

    db.refresh(customer)

    assert result is True
    assert customer.do_not_call is True


def test_opted_out_customer_cannot_receive_calls(db, customer):
    call_service.mark_do_not_call(db, customer.id)

    assert call_service.can_initiate_call(db, customer.id) is False


def test_unknown_customer_cannot_receive_calls(db):
    assert call_service.can_initiate_call(db, 999999) is False
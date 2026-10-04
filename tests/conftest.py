"""Shared fixtures for connector tests."""
from datetime import datetime
from unittest.mock import AsyncMock

import pytest

from src.models import Address, Order, OrderItem


@pytest.fixture
def sample_address() -> Address:
    return Address(
        first_name="Test",
        last_name="Buyer",
        city="Test City",
        state="TS",
        postcode="00000",
        country="IN",
    )


@pytest.fixture
def sample_order(sample_address) -> Order:
    return Order(
        id=41,
        number="41",
        status="processing",
        customer_id=7,
        billing=sample_address,
        shipping=sample_address,
        line_items=[
            OrderItem(
                id=1,
                name="Test Item",
                product_id=13,
                quantity=1,
                price="250.00",
                total="250.00",
                sku="TEST-ITEM",
            ),
        ],
        total="250.00",
        currency="INR",
        payment_method="card",
        payment_method_title="Card",
        date_created=datetime(2025, 1, 10, 10, 0, 0),
        date_modified=datetime(2025, 1, 10, 10, 0, 0),
    )


@pytest.fixture
def redis_stub():
    """In-memory Redis substitute used only for isolated unit tests."""
    redis = AsyncMock()
    redis.get = AsyncMock(return_value=None)
    redis.set = AsyncMock(return_value=True)
    redis.delete = AsyncMock(return_value=1)
    redis.exists = AsyncMock(return_value=0)
    redis.incr = AsyncMock(return_value=1)
    redis.expire = AsyncMock(return_value=True)
    redis.close = AsyncMock()
    return redis

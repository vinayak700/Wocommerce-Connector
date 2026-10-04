from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from src.app import create_app
from src.config import Settings
from src.tools.registry import ToolRegistry


ADDRESS = {"city": "Test City", "state": "TS", "postcode": "00000", "country": "IN"}
ORDER = {
    "id": 41,
    "number": "41",
    "status": "processing",
    "customer_id": 7,
    "billing": ADDRESS,
    "shipping": ADDRESS,
    "line_items": [],
    "total": "250.00",
    "currency": "INR",
    "payment_method": "card",
    "payment_method_title": "Card",
    "date_created": "2025-01-10T10:00:00",
    "date_modified": "2025-01-10T10:00:00",
}
CUSTOMER = {
    "id": 7,
    "email": "buyer@example.invalid",
    "first_name": "Test",
    "last_name": "Buyer",
    "username": "test-buyer",
    "billing": ADDRESS,
    "shipping": ADDRESS,
    "orders_count": 1,
    "total_spent": "250.00",
    "date_created": "2025-01-01T10:00:00",
}
PRODUCT = {
    "id": 13,
    "name": "Example Item",
    "slug": "example-item",
    "status": "publish",
    "type": "simple",
    "price": "250.00",
    "regular_price": "250.00",
    "stock_quantity": 2,
    "stock_status": "instock",
    "manage_stock": True,
    "categories": [],
    "images": [],
    "description": "",
    "short_description": "",
    "sku": "TEST-13",
    "date_created": "2025-01-01T10:00:00",
}


def woo_handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    headers = {"X-WP-Total": "1", "X-WP-TotalPages": "1"}

    if path.endswith("/system_status"):
        return httpx.Response(200, json={"environment": {}})
    if path.endswith("/orders/41/notes"):
        return httpx.Response(200, json=[])
    if path.endswith("/orders/41"):
        return httpx.Response(200, json=ORDER)
    if path.endswith("/customers/7/orders"):
        return httpx.Response(200, json=[ORDER], headers=headers)
    if path.endswith("/customers/7"):
        return httpx.Response(200, json=CUSTOMER)
    if path.endswith("/products/13"):
        return httpx.Response(200, json=PRODUCT)
    if path.endswith("/orders"):
        return httpx.Response(200, json=[ORDER], headers=headers)
    if path.endswith("/customers"):
        return httpx.Response(200, json=[CUSTOMER], headers=headers)
    if path.endswith("/products"):
        return httpx.Response(200, json=[PRODUCT], headers=headers)
    return httpx.Response(404, json={"message": "Resource not found"})


@pytest.fixture
def service_redis():
    redis = AsyncMock()
    redis.ping.return_value = True
    redis.close.return_value = None
    redis.get.return_value = None
    redis.set.return_value = True
    redis.delete.return_value = 1
    redis.register_script = MagicMock(return_value=AsyncMock(return_value=1))
    return redis


@pytest.fixture
def service_settings():
    return Settings(
        _env_file=None,
        woo_base_url="https://store.example",
        woo_consumer_key="test-consumer-key",
        woo_consumer_secret="test-consumer-secret",
        redis_url="redis://localhost:6379/1",
        cache_enabled=False,
        rate_limit_enabled=False,
        circuit_breaker_enabled=False,
    )


@pytest.fixture
async def app_client(service_settings, service_redis):
    api_transport = httpx.MockTransport(woo_handler)
    with (
        patch("src.app.get_settings", return_value=service_settings),
        patch("redis.asyncio.Redis.from_url", return_value=service_redis),
    ):
        app = create_app(woo_transport=api_transport)
        async with app.router.lifespan_context(app):
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                yield client


@pytest.mark.asyncio
async def test_health_reports_service(app_client):
    response = await app_client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_woocommerce_health_checks_configured_store(app_client):
    response = await app_client.get("/health/woocommerce")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_rest_lists_return_typed_records_and_pagination(app_client):
    for resource, expected_id in (("orders", 41), ("customers", 7), ("products", 13)):
        response = await app_client.get(f"/api/{resource}")
        assert response.status_code == 200
        payload = response.json()
        assert payload["total"] == 1
        assert payload["data"][0]["id"] == expected_id


@pytest.mark.asyncio
async def test_tool_endpoint_lists_and_executes_allowlisted_tools(app_client):
    listing = await app_client.get("/api/tools/")
    assert listing.status_code == 200
    payload = listing.json()
    assert payload["count"] == 10
    assert "search_orders" in {tool["name"] for tool in payload["tools"]}

    result = await app_client.post(
        "/api/tools/get_low_stock_products/execute", json={"threshold": 5}
    )
    assert result.status_code == 200
    assert result.json()["data"]["products"][0]["id"] == 13


@pytest.mark.asyncio
async def test_unknown_tool_is_rejected(app_client):
    response = await app_client.post("/api/tools/not-registered/execute", json={})
    assert response.status_code == 404


def test_mcp_spec_matches_registered_tool_shapes():
    with open("mcp_spec/tool_spec.json", encoding="utf-8") as file:
        spec = json.load(file)
    registered = [tool.to_mcp_tool() for tool in ToolRegistry.create_default().list_all()]
    assert spec["tools"] == registered

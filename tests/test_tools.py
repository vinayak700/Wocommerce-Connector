from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from src.models import ToolDefinition
from src.tools.executor import ToolExecutor
from src.tools.registry import ToolRegistry


def test_tool_registry_registers_and_retrieves():
    registry = ToolRegistry()
    tool = ToolDefinition(name="lookup", description="Read a record", parameters=[])
    registry.register(tool)
    assert registry.get("lookup") == tool


def test_default_registry_exposes_assessment_tools():
    registry = ToolRegistry.create_default()
    assert len(registry.list_all()) == 10
    assert registry.get("search_orders") is not None
    assert registry.get("get_low_stock_products") is not None


@pytest.mark.asyncio
async def test_executor_routes_order_search():
    orders = AsyncMock()
    orders.search.return_value = ([], 0)
    executor = ToolExecutor(orders=orders, products=AsyncMock(), customers=AsyncMock())

    result = await executor.execute("search_orders", {"status": "pending"})

    assert result.success
    assert result.data == {"orders": [], "total": 0}
    orders.search.assert_called_once_with(status="pending")


@pytest.mark.asyncio
async def test_executor_routes_product_lookup():
    product = SimpleNamespace(model_dump=lambda: {"id": 13, "name": "Example Item"})
    products = AsyncMock()
    products.get.return_value = product
    executor = ToolExecutor(orders=AsyncMock(), products=products, customers=AsyncMock())

    result = await executor.execute("get_product", {"product_id": 13})

    assert result.success
    assert result.data == {"id": 13, "name": "Example Item"}
    products.get.assert_called_once_with(13)


@pytest.mark.asyncio
async def test_executor_reports_unknown_tool():
    executor = ToolExecutor(orders=AsyncMock(), products=AsyncMock(), customers=AsyncMock())
    result = await executor.execute("unregistered", {})
    assert not result.success
    assert "Unknown tool" in result.error


@pytest.mark.asyncio
async def test_executor_reports_upstream_failure():
    orders = AsyncMock()
    orders.search.side_effect = RuntimeError("upstream unavailable")
    executor = ToolExecutor(orders=orders, products=AsyncMock(), customers=AsyncMock())

    result = await executor.execute("search_orders", {})

    assert not result.success
    assert "upstream unavailable" in result.error


@pytest.mark.asyncio
async def test_sales_summary_marks_capped_results_partial():
    order = SimpleNamespace(total="100.00", status="completed", line_items=[])
    orders = AsyncMock()
    orders.search.return_value = ([order], 120)
    executor = ToolExecutor(orders=orders, products=AsyncMock(), customers=AsyncMock())

    result = await executor.execute(
        "get_sales_summary",
        {"date_from": "2026-10-01", "date_to": "2026-10-03"},
    )

    assert result.success
    assert result.data["order_count"] == 1
    assert result.data["orders_analyzed"] == 1
    assert result.data["total_orders"] == 120
    assert result.data["is_complete"] is False
    assert result.data["currency"] is None


@pytest.mark.asyncio
async def test_sales_summary_reports_single_and_mixed_currency():
    orders_single = [
        SimpleNamespace(total="100.00", status="completed", currency="INR", line_items=[]),
        SimpleNamespace(total="50.00", status="completed", currency="INR", line_items=[]),
    ]
    orders_mock = AsyncMock()
    orders_mock.search.return_value = (orders_single, 2)
    executor = ToolExecutor(orders=orders_mock, products=AsyncMock(), customers=AsyncMock())

    res = await executor.execute(
        "get_sales_summary", {"date_from": "2026-10-01", "date_to": "2026-10-31"}
    )
    assert res.success
    assert res.data["currency"] == "INR"
    assert "currencies" not in res.data

    orders_mixed = [
        SimpleNamespace(total="100.00", status="completed", currency="USD", line_items=[]),
        SimpleNamespace(total="50.00", status="completed", currency="INR", line_items=[]),
    ]
    orders_mock.search.return_value = (orders_mixed, 2)
    res_mixed = await executor.execute(
        "get_sales_summary", {"date_from": "2026-10-01", "date_to": "2026-10-31"}
    )
    assert res_mixed.success
    assert res_mixed.data["currency"] == "MIXED"
    assert res_mixed.data["currencies"] == ["INR", "USD"]


def test_mcp_tool_spec_matches_registry_and_category_is_numeric_only():
    import json
    from pathlib import Path

    spec = json.loads(Path("mcp_spec/tool_spec.json").read_text(encoding="utf-8"))
    registry = ToolRegistry.create_default()
    expected = [t.to_mcp_tool() for t in registry.list_all()]
    assert spec["tools"] == expected

    search_products = registry.get("search_products")
    category_param = next(p for p in search_products.parameters if p.name == "category")
    assert "numeric" in category_param.description.lower()
    assert "400" in category_param.description


def test_mcp_server_exposes_read_only_instructions():
    from src.mcp.server import server

    assert server.instructions
    assert "read-only" in server.instructions.lower()
    assert "usd" in server.instructions.lower()


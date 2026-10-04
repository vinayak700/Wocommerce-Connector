from __future__ import annotations

from src.models import Address, Order, ToolDefinition, ToolParameter, ToolResult


def test_order_model_creation(sample_order: Order):
    assert sample_order.id == 41
    assert sample_order.status == "processing"
    assert sample_order.currency == "INR"
    assert len(sample_order.line_items) == 1


def test_tool_definition_to_mcp_schema():
    tool = ToolDefinition(
        name="lookup",
        description="Read a record",
        parameters=[ToolParameter(name="record_id", type="integer", description="Record ID", required=True)],
    )
    schema = tool.to_mcp_tool()
    assert schema["name"] == "lookup"
    assert schema["inputSchema"]["required"] == ["record_id"]
    assert schema["inputSchema"]["properties"]["record_id"]["type"] == "integer"


def test_tool_result_success():
    result = ToolResult(tool_name="lookup", success=True, data={"id": 1}, execution_time_ms=10.0)
    assert result.success
    assert result.data == {"id": 1}
    assert result.error is None


def test_tool_result_failure():
    result = ToolResult(tool_name="lookup", success=False, data=None, error="Unavailable", execution_time_ms=10.0)
    assert not result.success
    assert result.error == "Unavailable"


def test_address_model(sample_address: Address):
    assert sample_address.first_name == "Test"
    assert sample_address.country == "IN"
    assert sample_address.city == "Test City"

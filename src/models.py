"""Data models and API schemas for the WooCommerce Connector."""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Any, TypeVar, Generic
from pydantic import BaseModel, Field

T = TypeVar("T")


class Address(BaseModel):
    """WooCommerce Address model (Billing or Shipping)."""
    first_name: str = Field(default="", description="First name")
    last_name: str = Field(default="", description="Last name")
    company: str | None = Field(default=None, description="Company name")
    address_1: str = Field(default="", description="Address line 1")
    address_2: str | None = Field(default=None, description="Address line 2")
    city: str = Field(description="City")
    state: str = Field(description="State code")
    postcode: str = Field(description="Postal code")
    country: str = Field(default="IN", description="Country code")
    phone: str | None = Field(default=None, description="Phone number")
    email: str | None = Field(default=None, description="Email address")


class OrderItem(BaseModel):
    """WooCommerce Order Item model."""
    id: int = Field(description="Item ID")
    name: str = Field(description="Product name")
    product_id: int = Field(description="Product ID")
    quantity: int = Field(description="Quantity ordered")
    price: str = Field(description="Item price")
    total: str = Field(description="Line total")
    sku: str | None = Field(default=None, description="Product SKU")


class Order(BaseModel):
    """WooCommerce Order model."""
    id: int = Field(description="Order ID")
    number: str = Field(description="Order number")
    status: str = Field(description="Order status (e.g., pending, processing, completed)")
    customer_id: int = Field(description="Customer ID")
    billing: Address = Field(description="Billing address")
    shipping: Address = Field(description="Shipping address")
    line_items: list[OrderItem] = Field(description="Order line items")
    total: str = Field(description="Order total amount")
    currency: str = Field(default="INR", description="Currency code")
    payment_method: str = Field(description="Payment method code")
    payment_method_title: str = Field(description="Payment method display name")
    date_created: datetime = Field(description="Order creation date")
    date_modified: datetime = Field(description="Order modification date")
    customer_note: str | None = Field(default=None, description="Note left by customer")
    shipping_total: str | None = Field(default=None, description="Shipping total amount")


class Product(BaseModel):
    """WooCommerce Product model."""
    id: int = Field(description="Product ID")
    name: str = Field(description="Product name")
    slug: str = Field(description="Product slug")
    status: str = Field(description="Product status")
    type: str = Field(default="simple", description="Product type")
    price: str = Field(description="Current price")
    regular_price: str = Field(description="Regular price")
    sale_price: str | None = Field(default=None, description="Sale price")
    stock_quantity: int | None = Field(default=None, description="Available stock quantity")
    stock_status: str = Field(description="Stock status (instock, outofstock, onbackorder)")
    manage_stock: bool = Field(description="Whether stock is managed")
    categories: list[dict] = Field(description="Product categories")
    images: list[dict] = Field(description="Product images")
    description: str = Field(description="Product full description")
    short_description: str = Field(description="Product short description")
    sku: str = Field(description="Product SKU")
    weight: str | None = Field(default=None, description="Product weight")
    dimensions: dict | None = Field(default=None, description="Product dimensions")
    date_created: datetime = Field(description="Product creation date")


class Customer(BaseModel):
    """WooCommerce Customer model."""
    id: int = Field(description="Customer ID")
    email: str = Field(description="Customer email")
    first_name: str = Field(description="First name")
    last_name: str = Field(description="Last name")
    username: str = Field(description="Username")
    billing: Address = Field(description="Billing address")
    shipping: Address = Field(description="Shipping address")
    orders_count: int = Field(description="Total number of orders")
    total_spent: str = Field(description="Total amount spent")
    date_created: datetime = Field(description="Customer creation date")
    avatar_url: str | None = Field(default=None, description="Avatar URL")


class ToolParameter(BaseModel):
    """Parameter definition for a tool."""
    name: str = Field(description="Parameter name")
    type: str = Field(description="Parameter type (string, integer, number, boolean)")
    description: str = Field(description="Parameter description")
    required: bool = Field(default=False, description="Whether the parameter is required")
    enum: list[str] | None = Field(default=None, description="Allowed values")
class ToolDefinition(BaseModel):
    """Tool definition for function calling and MCP."""
    name: str = Field(description="Tool name")
    description: str = Field(description="Tool description")
    parameters: list[ToolParameter] = Field(description="Tool parameters")

    def to_mcp_tool(self) -> dict:
        """Convert tool definition to MCP tool format."""
        properties = {}
        required = []

        for param in self.parameters:
            prop = {
                "type": param.type,
                "description": param.description
            }
            if param.enum:
                prop["enum"] = param.enum
            properties[param.name] = prop

            if param.required:
                required.append(param.name)

        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": {
                "type": "object",
                "properties": properties,
                "required": required
            }
        }


class ToolResult(BaseModel):
    """Result of a tool execution."""
    tool_name: str = Field(description="Name of the tool executed")
    success: bool = Field(description="Whether the execution was successful")
    data: Any = Field(description="Execution result data")
    error: str | None = Field(default=None, description="Error message if failed")
    execution_time_ms: float = Field(description="Execution time in milliseconds")
    cached: bool = Field(default=False, description="Whether the result was from cache")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Execution timestamp")


class HealthResponse(BaseModel):
    """Response model for health checks."""
    status: str = Field(description="Overall status")
    service: str = Field(description="Service name")
    version: str = Field(default="1.0.0", description="Service version")
    checks: dict = Field(default_factory=dict, description="Detailed health checks")


class MetricsResponse(BaseModel):
    """Response model for system metrics."""
    total_requests: int = Field(description="Total number of requests processed")
    cache_hit_rate: float = Field(description="Cache hit rate percentage")
    avg_latency_ms: float = Field(description="Average request latency in milliseconds")
    rate_limit_hits: int = Field(description="Number of rate limit rejections")
    circuit_breaker_trips: int = Field(description="Number of times circuit breaker tripped")
    tools_executed: int = Field(description="Total number of tools executed")
    errors: int = Field(description="Total number of errors encountered")
    uptime_seconds: float = Field(description="System uptime in seconds")


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated response model."""
    data: list[T] = Field(description="Page data")
    total: int = Field(description="Total number of items")
    page: int = Field(description="Current page number")
    per_page: int = Field(description="Number of items per page")
    total_pages: int = Field(description="Total number of pages")
    
    model_config = {"from_attributes": True}

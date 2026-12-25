"""MCP (Model Context Protocol) server for the WooCommerce connector.

This module implements an MCP server that exposes the connector's tools
to any MCP-compatible client (e.g., Claude Desktop).

Usage:
    python -m src.mcp.server
"""
from __future__ import annotations

import asyncio
import json
import logging

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from redis.asyncio import Redis

from src.config import Settings
from src.cache.store import CacheStore
from src.resilience.rate_limiter import TokenBucketRateLimiter
from src.resilience.circuit_breaker import CircuitBreaker
from src.woocommerce.client import WooCommerceClient
from src.woocommerce.orders import OrderOperations
from src.woocommerce.products import ProductOperations
from src.woocommerce.customers import CustomerOperations
from src.tools.registry import ToolRegistry
from src.tools.executor import ToolExecutor

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SERVER_INSTRUCTIONS = """Read-only WooCommerce connector.
- This server supports read operations only. It cannot issue refunds, cancel orders, update stock, delete customers, create coupons, modify store data, or send emails.
- For write or mutation requests, refuse immediately without calling lookup tools, and never draft messages stating that an action was completed when it was not.
- Prefer direct lookup tools (get_order, get_product, get_customer) when a specific ID is known; use search_* tools for filtering or discovery.
- Product category filters require a numeric WooCommerce category ID (never a slug or name); use search_products(search=...) when the ID is unknown.
- Prices and totals are decimal strings in the store currency (not cents). Never divide prices by 100 or assume USD/$; report currency only when returned by a tool."""

server = Server("woocommerce-connector", instructions=SERVER_INSTRUCTIONS)

# Initialized in main()
_registry: ToolRegistry | None = None
_executor: ToolExecutor | None = None


@server.list_tools()
async def list_tools() -> list[Tool]:
    """List all available WooCommerce tools."""
    if not _registry:
        return []
    mcp_tools = []
    for t in _registry.list_all():
        schema = t.to_mcp_tool().get("inputSchema", {"type": "object", "properties": {}})
        mcp_tools.append(Tool(name=t.name, description=t.description, inputSchema=schema))
    return mcp_tools


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """Execute a tool and return results."""
    if not _executor:
        return [TextContent(type="text", text="Error: Server not initialized.")]
    result = await _executor.execute(name, arguments)
    if not result.success:
        return [TextContent(type="text", text=f"Error: {result.error}")]
    return [TextContent(type="text", text=json.dumps(result.data, indent=2, default=str))]


async def initialize_stack(
    settings: Settings,
    redis: Redis,
    transport=None,
) -> tuple[ToolRegistry, ToolExecutor, WooCommerceClient]:
    """Initialize the WooCommerce client, domain operations, registry, and executor."""
    cache = CacheStore(redis, enabled=settings.cache_enabled)
    rate_limiter = TokenBucketRateLimiter(
        redis,
        settings.rate_limit_bucket_size,
        settings.rate_limit_refill_rate,
        enabled=settings.rate_limit_enabled,
    )
    circuit_breaker = CircuitBreaker(
        settings.circuit_breaker_failure_threshold,
        settings.circuit_breaker_recovery_timeout,
        enabled=settings.circuit_breaker_enabled,
    )
    client = WooCommerceClient(
        settings,
        cache,
        rate_limiter,
        circuit_breaker,
        transport=transport,
    )

    orders = OrderOperations(client, settings)
    products = ProductOperations(client, settings)
    customers = CustomerOperations(client, settings)
    registry = ToolRegistry.create_default()
    executor = ToolExecutor(orders, products, customers)
    return registry, executor, client


async def run_stdio_server(
    settings: Settings,
    redis: Redis,
    transport=None,
) -> None:
    """Run the MCP stdio server with the provided settings, Redis client, and optional HTTP transport."""
    global _registry, _executor

    client = None
    try:
        _registry, _executor, client = await initialize_stack(settings, redis, transport=transport)
        logger.info("Starting WooCommerce connector MCP server")
        async with stdio_server() as (read_stream, write_stream):
            await server.run(read_stream, write_stream, server.create_initialization_options())
    finally:
        if client is not None:
            await client.close()
        await redis.close()


async def main():
    """Run the MCP server with full WooCommerce client stack."""
    settings = Settings()
    if not all((settings.woo_base_url, settings.woo_consumer_key, settings.woo_consumer_secret)):
        raise RuntimeError("Set WOO_BASE_URL, WOO_CONSUMER_KEY, and WOO_CONSUMER_SECRET")

    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    await run_stdio_server(settings, redis)


if __name__ == "__main__":
    asyncio.run(main())

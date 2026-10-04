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

server = Server("woocommerce-connector")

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


async def main():
    """Run the MCP server with full WooCommerce client stack."""
    global _registry, _executor

    settings = Settings()
    if not all((settings.woo_base_url, settings.woo_consumer_key, settings.woo_consumer_secret)):
        raise RuntimeError("Set WOO_BASE_URL, WOO_CONSUMER_KEY, and WOO_CONSUMER_SECRET")

    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    client = None
    try:
        cache = CacheStore(redis, enabled=settings.cache_enabled)
        rate_limiter = TokenBucketRateLimiter(
            redis, settings.rate_limit_bucket_size, settings.rate_limit_refill_rate
        )
        circuit_breaker = CircuitBreaker(
            settings.circuit_breaker_failure_threshold,
            settings.circuit_breaker_recovery_timeout,
        )
        client = WooCommerceClient(settings, cache, rate_limiter, circuit_breaker)

        orders = OrderOperations(client, settings)
        products = ProductOperations(client, settings)
        customers = CustomerOperations(client, settings)
        _registry = ToolRegistry.create_default()
        _executor = ToolExecutor(orders, products, customers)

        logger.info("Starting WooCommerce connector MCP server")
        async with stdio_server() as (read_stream, write_stream):
            await server.run(read_stream, write_stream, server.create_initialization_options())
    finally:
        if client is not None:
            await client.close()
        await redis.close()


if __name__ == "__main__":
    asyncio.run(main())

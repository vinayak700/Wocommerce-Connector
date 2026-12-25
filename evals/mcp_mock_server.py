"""MCP stdio server entrypoint backed by the deterministic mock store.

Run directly with:
    python -m evals.mcp_mock_server

This launches the exact `src.mcp.server` MCP server, `ToolRegistry`,
`ToolExecutor`, and `WooCommerceClient` stack over stdio using `MockTransport`
and an in-memory Redis stub so evaluations require zero external credentials.
"""
from __future__ import annotations

import asyncio
import logging
import sys

from evals.mock_store import create_mock_transport, create_redis_stub
from src.config import Settings
from src.mcp.server import run_stdio_server


async def main() -> None:
    logging.basicConfig(
        level=logging.WARNING,
        stream=sys.stderr,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        force=True,
    )
    settings = Settings(
        _env_file=None,
        woo_base_url="https://mock-store.example",
        woo_consumer_key="ck_eval_mock",
        woo_consumer_secret="cs_eval_mock",
        cache_enabled=False,
        rate_limit_enabled=False,
        circuit_breaker_enabled=False,
    )
    redis = create_redis_stub()
    transport = create_mock_transport()
    await run_stdio_server(settings, redis, transport=transport)


if __name__ == "__main__":
    asyncio.run(main())

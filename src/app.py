"""FastAPI application for the WooCommerce connector."""
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from redis.asyncio import Redis

from src.api.connector_routes import router as connector_router
from src.api.health import router as health_router
from src.api.tool_routes import router as tool_router
from src.cache.store import CacheStore
from src.config import get_settings
from src.resilience.circuit_breaker import CircuitBreaker
from src.resilience.rate_limiter import TokenBucketRateLimiter
from src.tools.executor import ToolExecutor
from src.tools.registry import ToolRegistry
from src.woocommerce.client import WooCommerceClient
from src.woocommerce.customers import CustomerOperations
from src.woocommerce.orders import OrderOperations
from src.woocommerce.products import ProductOperations

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if not all((settings.woo_base_url, settings.woo_consumer_key, settings.woo_consumer_secret)):
        raise RuntimeError("Set WOO_BASE_URL, WOO_CONSUMER_KEY, and WOO_CONSUMER_SECRET")
    app.state.settings = settings
    app.state.start_time = time.time()

    redis = Redis.from_url(settings.redis_url, decode_responses=True)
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
        transport=getattr(app.state, "woo_transport", None),
    )

    orders = OrderOperations(client, settings)
    products = ProductOperations(client, settings)
    customers = CustomerOperations(client, settings)
    registry = ToolRegistry.create_default()
    executor = ToolExecutor(orders, products, customers)

    app.state.redis = redis
    app.state.cache = cache
    app.state.rate_limiter = rate_limiter
    app.state.circuit_breaker = circuit_breaker
    app.state.client = client
    app.state.orders = orders
    app.state.products = products
    app.state.customers = customers
    app.state.registry = registry
    app.state.executor = executor

    logger.info("WooCommerce connector started for %s", settings.woo_base_url)
    try:
        yield
    finally:
        await client.close()
        await redis.close()


def create_app(woo_transport=None) -> FastAPI:
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    app = FastAPI(
        title=settings.app_name,
        description="Read-only WooCommerce data access through REST and MCP tools.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.woo_transport = woo_transport
    app.include_router(connector_router)
    app.include_router(tool_router)
    app.include_router(health_router)
    return app


app = create_app()

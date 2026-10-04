from __future__ import annotations

import base64

import httpx
import pytest

from src.config import Settings
from src.resilience.circuit_breaker import CircuitBreaker
from src.woocommerce.client import (
    RateLimitExceeded,
    ResourceNotFound,
    WooCommerceClient,
    WooCommerceError,
)


class MemoryCache:
    def __init__(self):
        self.values = {}

    def make_key(self, resource, params=None):
        return f"{resource}:{params}"

    async def get(self, key):
        return self.values.get(key)

    async def set(self, key, value, ttl=None):
        self.values[key] = value


class CountingLimiter:
    def __init__(self, allowed=True):
        self.allowed = allowed
        self.calls = 0

    async def acquire(self, max_wait=5.0):
        self.calls += 1
        return self.allowed


def make_client(handler, cache=None, limiter=None, circuit_breaker=None, retry_max_attempts=3):
    settings = Settings(
        _env_file=None,
        woo_base_url="https://store.example",
        woo_consumer_key="consumer-key",
        woo_consumer_secret="consumer-secret",
        retry_max_attempts=retry_max_attempts,
        retry_base_delay=0,
        retry_jitter=0,
    )
    transport = httpx.MockTransport(handler)
    return WooCommerceClient(
        settings,
        cache or MemoryCache(),
        limiter or CountingLimiter(),
        circuit_breaker or CircuitBreaker(enabled=False),
        transport=transport,
    )


def test_custom_ca_bundle_is_passed_to_http_client(monkeypatch):
    captured = {}

    def fake_async_client(**kwargs):
        captured.update(kwargs)
        return object()

    monkeypatch.setattr("src.woocommerce.client.httpx.AsyncClient", fake_async_client)
    settings = Settings(
        _env_file=None,
        woo_base_url="https://store.example",
        woo_consumer_key="test-key",
        woo_consumer_secret="test-secret",
        woo_ca_bundle="C:/certs/store-ca.pem",
    )

    WooCommerceClient(
        settings,
        MemoryCache(),
        CountingLimiter(),
        CircuitBreaker(enabled=False),
    )

    assert captured["verify"] == "C:/certs/store-ca.pem"


@pytest.mark.asyncio
async def test_consumer_key_and_secret_are_sent_with_basic_auth():
    captured = {}

    def handler(request):
        captured.update(request.headers)
        return httpx.Response(200, json=[])

    client = make_client(handler)
    try:
        await client.get("orders")
    finally:
        await client.close()

    expected = base64.b64encode(b"consumer-key:consumer-secret").decode("ascii")
    assert captured["authorization"] == f"Basic {expected}"


@pytest.mark.asyncio
async def test_429_is_retried_and_each_attempt_is_rate_limited():
    attempts = 0
    limiter = CountingLimiter()

    def handler(request):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        return httpx.Response(200, json=[{"id": 7}])

    client = make_client(handler, limiter=limiter)
    try:
        assert await client.get("orders") == [{"id": 7}]
    finally:
        await client.close()

    assert attempts == 2
    assert limiter.calls == 2


@pytest.mark.asyncio
async def test_pagination_headers_are_normalized_and_cached_with_results():
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            json=[{"id": 7}],
            headers={"X-WP-Total": "28", "X-WP-TotalPages": "4"},
        )

    cache = MemoryCache()
    client = make_client(handler, cache=cache)
    try:
        first = await client.get_with_headers("orders", {"page": 1}, cache_ttl=60)
        second = await client.get_with_headers("orders", {"page": 1}, cache_ttl=60)
    finally:
        await client.close()

    assert first == second
    assert first[1]["x-wp-total"] == "28"
    assert calls == 1


@pytest.mark.asyncio
async def test_local_rate_limit_rejection_does_not_call_upstream():
    limiter = CountingLimiter(allowed=False)
    client = make_client(
        lambda request: httpx.Response(200, json=[]),
        limiter=limiter,
    )
    try:
        with pytest.raises(RateLimitExceeded):
            await client.get("orders")
    finally:
        await client.close()

    assert limiter.calls == 1


@pytest.mark.asyncio
async def test_non_retryable_not_found_is_mapped_cleanly():
    calls = 0

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(404)

    client = make_client(handler)
    try:
        with pytest.raises(ResourceNotFound):
            await client.get("orders/999")
    finally:
        await client.close()

    assert calls == 1


@pytest.mark.asyncio
async def test_not_found_does_not_trip_upstream_circuit_breaker():
    breaker = CircuitBreaker(failure_threshold=1, enabled=True)
    client = make_client(
        lambda request: httpx.Response(404),
        circuit_breaker=breaker,
        retry_max_attempts=1,
    )
    try:
        with pytest.raises(ResourceNotFound):
            await client.get("orders/999")
    finally:
        await client.close()

    assert breaker.state == CircuitBreaker.CLOSED


@pytest.mark.asyncio
async def test_upstream_server_error_trips_circuit_after_retries_exhaust():
    breaker = CircuitBreaker(failure_threshold=1, enabled=True)
    client = make_client(
        lambda request: httpx.Response(503),
        circuit_breaker=breaker,
        retry_max_attempts=1,
    )
    try:
        with pytest.raises(WooCommerceError, match="HTTP error"):
            await client.get("orders")
    finally:
        await client.close()

    assert breaker.state == CircuitBreaker.OPEN


def test_non_local_http_store_is_rejected_before_credentials_are_sent():
    settings = Settings(
        _env_file=None,
        woo_base_url="http://store.example",
        woo_consumer_key="consumer-key",
        woo_consumer_secret="consumer-secret",
    )

    with pytest.raises(ValueError, match="require HTTPS"):
        WooCommerceClient(
            settings,
            MemoryCache(),
            CountingLimiter(),
            CircuitBreaker(enabled=False),
        )

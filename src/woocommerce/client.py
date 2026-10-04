from __future__ import annotations
import logging
import time
from typing import Any
from urllib.parse import urlparse

import httpx

from src.auth.woo_auth import WooCommerceAuth
from src.cache.store import CacheStore
from src.config import Settings
from src.resilience.circuit_breaker import CircuitBreaker
from src.resilience.rate_limiter import TokenBucketRateLimiter
from src.resilience.retry import with_retry

logger = logging.getLogger(__name__)


class WooCommerceError(Exception):
    """Base exception for WooCommerce client."""
    pass


class RateLimitExceeded(WooCommerceError):
    pass


class CircuitOpenError(WooCommerceError):
    pass


class ResourceNotFound(WooCommerceError):
    pass


class WooCommerceClient:
    """HTTP client for WooCommerce REST API with resilience."""

    def __init__(
        self,
        settings: Settings,
        cache: CacheStore,
        rate_limiter: TokenBucketRateLimiter,
        circuit_breaker: CircuitBreaker,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self._settings = settings
        parsed_base_url = urlparse(settings.woo_base_url)
        if not settings.woo_base_url or not settings.woo_consumer_key or not settings.woo_consumer_secret:
            raise ValueError("Set WOO_BASE_URL, WOO_CONSUMER_KEY, and WOO_CONSUMER_SECRET")
        if parsed_base_url.scheme not in {"http", "https"}:
            raise ValueError("WooCommerce base URL must use HTTP or HTTPS")
        local_hosts = {"localhost", "127.0.0.1", "::1"}
        if parsed_base_url.scheme != "https" and parsed_base_url.hostname not in local_hosts:
            raise ValueError("WooCommerce credentials require HTTPS")
        base_url = settings.woo_base_url.rstrip("/")

        self._auth = WooCommerceAuth(settings.woo_consumer_key, settings.woo_consumer_secret)
        self._cache = cache
        self._rate_limiter = rate_limiter
        self._circuit_breaker = circuit_breaker
        self._http = httpx.AsyncClient(
            base_url=f"{base_url}/wp-json/{settings.woo_api_version}",
            timeout=settings.woo_timeout,
            headers=self._auth.get_auth_header(),
            verify=settings.woo_ca_bundle or True,
            transport=transport,
        )
        self._request_count = 0
        self._error_count = 0
        self._total_latency_ms = 0.0

    async def get(
        self, endpoint: str, params: dict[str, Any] | None = None, cache_ttl: int | None = None
    ) -> dict | list:
        """Make authenticated GET request with cache, rate limiting, circuit breaking, and retry.

        Flow: cache check -> circuit breaker -> rate-limited retries -> cache store
        """
        # 1. Check cache
        cache_key = self._cache.make_key(endpoint, params)
        cached = await self._cache.get(cache_key)
        if cached is not None:
            return cached

        # 2. Circuit breaker
        if not self._circuit_breaker.allow_request():
            raise CircuitOpenError(f"Circuit is open (state: {self._circuit_breaker.state})")

        # 3. Make request with retry
        start = time.monotonic()
        try:
            response = await with_retry(
                lambda: self._send_get(endpoint, params),
                max_attempts=self._settings.retry_max_attempts,
                base_delay=self._settings.retry_base_delay,
                multiplier=self._settings.retry_multiplier,
                jitter=self._settings.retry_jitter,
            )
            
            data = response.json()
            
            self._circuit_breaker.record_success()
            self._request_count += 1
            elapsed = (time.monotonic() - start) * 1000
            self._total_latency_ms += elapsed

            # 5. Cache
            if cache_ttl:
                await self._cache.set(cache_key, data, cache_ttl)

            return data
        except httpx.HTTPStatusError as e:
            if e.response.status_code >= 500:
                self._circuit_breaker.record_failure()
            else:
                # Client errors and throttling mean the upstream is reachable.
                self._circuit_breaker.record_success()
            self._error_count += 1
            if e.response.status_code == 404:
                raise ResourceNotFound(f"Resource not found: {endpoint}") from e
            raise WooCommerceError(f"HTTP error: {e}") from e
        except ResourceNotFound:
            self._circuit_breaker.record_success()
            self._error_count += 1
            raise
        except RateLimitExceeded:
            self._error_count += 1
            raise
        except Exception as e:
            self._circuit_breaker.record_failure()
            self._error_count += 1
            logger.error(f"Error fetching {endpoint}: {e}")
            raise WooCommerceError(f"Request failed: {e}") from e

    async def get_with_headers(
        self, endpoint: str, params: dict[str, Any] | None = None, cache_ttl: int | None = None
    ) -> tuple[list | dict, dict[str, str]]:
        """GET a response with pagination headers, preserving both in cache."""
        # Preserve pagination headers with the cached data.
        cache_key = self._cache.make_key(endpoint, params)
        if cache_ttl:
            cached = await self._cache.get(cache_key)
            if isinstance(cached, dict) and cached.get("_connector_cache_entry") is True:
                return cached["data"], cached["headers"]

        if not self._circuit_breaker.allow_request():
            raise CircuitOpenError(f"Circuit is open (state: {self._circuit_breaker.state})")

        start = time.monotonic()
        try:
            response = await with_retry(
                lambda: self._send_get(endpoint, params),
                max_attempts=self._settings.retry_max_attempts,
                base_delay=self._settings.retry_base_delay,
                multiplier=self._settings.retry_multiplier,
                jitter=self._settings.retry_jitter,
            )

            data = response.json()
            headers = {key.lower(): value for key, value in response.headers.items()}
            if cache_ttl:
                await self._cache.set(
                    cache_key,
                    {"_connector_cache_entry": True, "data": data, "headers": headers},
                    cache_ttl,
                )
            
            self._circuit_breaker.record_success()
            self._request_count += 1
            elapsed = (time.monotonic() - start) * 1000
            self._total_latency_ms += elapsed

            return data, headers
            
        except httpx.HTTPStatusError as e:
            if e.response.status_code >= 500:
                self._circuit_breaker.record_failure()
            else:
                self._circuit_breaker.record_success()
            self._error_count += 1
            if e.response.status_code == 404:
                raise ResourceNotFound(f"Resource not found: {endpoint}") from e
            raise WooCommerceError(f"HTTP error: {e}") from e
        except ResourceNotFound:
            self._circuit_breaker.record_success()
            self._error_count += 1
            raise
        except RateLimitExceeded:
            self._error_count += 1
            raise
        except Exception as e:
            self._circuit_breaker.record_failure()
            self._error_count += 1
            logger.error(f"Error fetching {endpoint} with headers: {e}")
            raise WooCommerceError(f"Request failed: {e}") from e

    async def _send_get(self, endpoint: str, params: dict[str, Any] | None) -> httpx.Response:
        """Rate-limit every retry attempt and raise status errors for retry policy."""
        acquired = await self._rate_limiter.acquire(self._settings.rate_limit_max_wait)
        if not acquired:
            raise RateLimitExceeded("Rate limit exceeded")

        response = await self._http.get(f"/{endpoint.lstrip('/')}", params=params)
        response.raise_for_status()
        return response

    async def check_connection(self) -> bool:
        """Check if WooCommerce is reachable."""
        try:
            response = await self._http.get("/system_status")
            return response.status_code == 200
        except Exception:
            return False

    @property
    def metrics(self) -> dict[str, Any]:
        """Request metrics."""
        avg = self._total_latency_ms / max(self._request_count, 1)
        return {
            "requests": self._request_count,
            "errors": self._error_count,
            "avg_latency_ms": round(avg, 2),
        }

    async def close(self):
        await self._http.aclose()

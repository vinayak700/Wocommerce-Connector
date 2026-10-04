from __future__ import annotations
import pytest
import time
from unittest.mock import AsyncMock
from httpx import HTTPStatusError, Request, Response
from src.resilience.circuit_breaker import CircuitBreaker
from src.resilience.retry import with_retry

def test_circuit_breaker_transitions():
    cb = CircuitBreaker(failure_threshold=2, recovery_timeout=1)
    assert cb.state == CircuitBreaker.CLOSED
    cb.record_failure()
    assert cb.state == CircuitBreaker.CLOSED
    cb.record_failure()
    assert cb.state == CircuitBreaker.OPEN
    time.sleep(1.1)
    assert cb.allow_request() is True
    assert cb.state == CircuitBreaker.HALF_OPEN
    cb.record_success()
    assert cb.state == CircuitBreaker.CLOSED

def test_circuit_breaker_trips_after_threshold():
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=10)
    for _ in range(3):
        cb.record_failure()
    assert cb.state == CircuitBreaker.OPEN
    assert cb.allow_request() is False

def test_circuit_breaker_recovery_timeout():
    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=0.1)
    cb.record_failure()
    assert cb.state == CircuitBreaker.OPEN
    time.sleep(0.2)
    assert cb.allow_request() is True
    assert cb.state == CircuitBreaker.HALF_OPEN

def test_circuit_breaker_disabled():
    cb = CircuitBreaker(failure_threshold=1, enabled=False)
    cb.record_failure()
    assert cb.state == CircuitBreaker.CLOSED
    assert cb.allow_request() is True

@pytest.mark.asyncio
async def test_retry_success():
    func = AsyncMock(return_value="success")
    result = await with_retry(func)
    assert result == "success"
    assert func.call_count == 1

@pytest.mark.asyncio
async def test_retry_retryable_status():
    request = Request("GET", "http://test")
    response = Response(429, request=request)
    error = HTTPStatusError("429 Too Many Requests", request=request, response=response)
    
    func = AsyncMock()
    func.side_effect = [error, "success"]
    
    result = await with_retry(func, base_delay=0.01)
    assert result == "success"
    assert func.call_count == 2

@pytest.mark.asyncio
async def test_retry_gives_up_after_max_attempts():
    request = Request("GET", "http://test")
    response = Response(500, request=request)
    error = HTTPStatusError("500 Internal Error", request=request, response=response)
    
    func = AsyncMock(side_effect=error)
    
    with pytest.raises(HTTPStatusError):
        await with_retry(func, max_attempts=2, base_delay=0.01)
    
    assert func.call_count == 2

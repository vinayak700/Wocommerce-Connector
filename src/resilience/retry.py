import asyncio
import random
import logging
from typing import Callable, TypeVar, Awaitable
from httpx import HTTPStatusError, TransportError

logger = logging.getLogger(__name__)
T = TypeVar("T")

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

async def with_retry(
    func: Callable[[], Awaitable[T]],
    max_attempts: int = 3,
    base_delay: float = 1.0,
    multiplier: float = 2.0,
    jitter: float = 0.25,
) -> T:
    """Execute async function with exponential backoff retry.
    
    Only retries on retryable HTTP status codes (429, 5xx).
    Non-retryable errors (400, 401, 403, 404) are raised immediately.
    """
    attempt = 1
    delay = base_delay

    while True:
        try:
            return await func()
        except HTTPStatusError as e:
            status = e.response.status_code
            if status not in RETRYABLE_STATUS_CODES or attempt >= max_attempts:
                logger.error(f"Request failed permanently after {attempt} attempts: {e}")
                raise
                
            retry_after = e.response.headers.get("Retry-After") if status == 429 else None
            try:
                sleep_time = min(max(float(retry_after), 0.0), 30.0) if retry_after else None
            except ValueError:
                sleep_time = None
            if sleep_time is None:
                jitter_amount = delay * jitter * random.uniform(-1, 1)
                sleep_time = max(0.0, delay + jitter_amount)
            
            logger.warning(f"Request failed with {status}, retrying in {sleep_time:.2f}s (attempt {attempt}/{max_attempts})")
            
            await asyncio.sleep(sleep_time)
            attempt += 1
            delay *= multiplier
        except TransportError as e:
            if attempt >= max_attempts:
                logger.error(f"Request failed permanently after {attempt} attempts: {e}")
                raise
            
            jitter_amount = delay * jitter * random.uniform(-1, 1)
            sleep_time = max(0.0, delay + jitter_amount)
            
            logger.warning(f"Transport failed, retrying in {sleep_time:.2f}s (attempt {attempt}/{max_attempts}): {e}")
            
            await asyncio.sleep(sleep_time)
            attempt += 1
            delay *= multiplier

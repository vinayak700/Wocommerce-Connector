import asyncio
import time
import logging
from redis.asyncio import Redis

logger = logging.getLogger(__name__)

LUA_SCRIPT = """
local key = KEYS[1]
local bucket_size = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local now = tonumber(ARGV[3])

local last_refill = tonumber(redis.call('HGET', key, 'last_refill') or 0)
local tokens = tonumber(redis.call('HGET', key, 'tokens') or bucket_size)

if last_refill > 0 then
    local elapsed = now - last_refill
    local added_tokens = elapsed * refill_rate
    tokens = math.min(bucket_size, tokens + added_tokens)
else
    tokens = bucket_size
end

if tokens >= 1 then
    tokens = tokens - 1
    redis.call('HSET', key, 'last_refill', now, 'tokens', tokens)
    redis.call('EXPIRE', key, math.ceil(bucket_size / refill_rate))
    return 1
else
    redis.call('HSET', key, 'last_refill', now, 'tokens', tokens)
    redis.call('EXPIRE', key, math.ceil(bucket_size / refill_rate))
    return 0
end
"""

class TokenBucketRateLimiter:
    """Token bucket rate limiter using Redis for state."""
    
    def __init__(self, redis: Redis, bucket_size: int = 25, refill_rate: float = 10.0, enabled: bool = True):
        self._redis = redis
        self._enabled = enabled
        self._bucket_size = bucket_size
        self._refill_rate = refill_rate
        self._key = "ratelimit:woo:bucket"
        self._tokens_acquired = 0
        self._tokens_rejected = 0
        self._script = self._redis.register_script(LUA_SCRIPT)
    
    async def acquire(self, max_wait: float = 5.0) -> bool:
        """Try to acquire a token. Waits up to max_wait seconds. Returns True if acquired."""
        if not self._enabled:
            return True
            
        start_time = time.time()
        while True:
            now = time.time()
            success = await self._script(
                keys=[self._key],
                args=[self._bucket_size, self._refill_rate, now]
            )
            
            if success:
                self._tokens_acquired += 1
                return True
                
            elapsed = time.time() - start_time
            if elapsed >= max_wait:
                self._tokens_rejected += 1
                return False
                
            await asyncio.sleep(0.1)
    
    async def get_state(self) -> dict:
        """Return current rate limiter state for metrics."""
        return {
            "tokens_acquired": self._tokens_acquired,
            "tokens_rejected": self._tokens_rejected,
            "enabled": self._enabled,
            "bucket_size": self._bucket_size,
            "refill_rate": self._refill_rate
        }

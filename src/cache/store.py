from __future__ import annotations
import json
import hashlib
import logging
from typing import Any
from redis.asyncio import Redis

logger = logging.getLogger(__name__)

class CacheStore:
    """Redis-backed cache for WooCommerce API responses."""
    
    def __init__(self, redis: Redis, enabled: bool = True, default_ttl: int = 300):
        self._redis = redis
        self._enabled = enabled
        self._default_ttl = default_ttl
        self._hits = 0
        self._misses = 0
    
    def make_key(self, resource: str, params: dict | None = None) -> str:
        """Generate cache key from resource and params.
        
        Pattern: woo:{resource}:{sorted_params_hash}
        Example: woo:orders:a3f2b1c4
        """
        if not params:
            return f"woo:{resource}:none"
            
        sorted_params = json.dumps(params, sort_keys=True)
        param_hash = hashlib.md5(sorted_params.encode()).hexdigest()[:8]
        return f"woo:{resource}:{param_hash}"
    
    async def get(self, key: str) -> Any | None:
        """Get cached value. Returns None on miss."""
        if not self._enabled:
            return None
            
        try:
            val = await self._redis.get(key)
            if val is not None:
                self._hits += 1
                return json.loads(val)
            self._misses += 1
            return None
        except Exception as e:
            logger.error(f"Cache get error for key {key}: {e}")
            self._misses += 1
            return None
    
    async def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        """Cache value with TTL."""
        if not self._enabled:
            return
            
        try:
            serialized = json.dumps(value)
            await self._redis.set(key, serialized, ex=ttl or self._default_ttl)
        except Exception as e:
            logger.error(f"Cache set error for key {key}: {e}")
    
    async def invalidate(self, pattern: str) -> int:
        """Invalidate keys matching pattern. Returns count deleted."""
        if not self._enabled:
            return 0
            
        try:
            count = 0
            async for key in self._redis.scan_iter(match=pattern):
                await self._redis.delete(key)
                count += 1
            return count
        except Exception as e:
            logger.error(f"Cache invalidate error for pattern {pattern}: {e}")
            return 0
    
    @property
    def hit_rate(self) -> float:
        """Cache hit rate as percentage."""
        total = self._hits + self._misses
        if total == 0:
            return 0.0
        return (self._hits / total) * 100.0
    
    @property
    def stats(self) -> dict:
        """Cache statistics."""
        return {
            "hits": self._hits,
            "misses": self._misses,
            "hit_rate": self.hit_rate,
            "enabled": self._enabled
        }
    
    async def close(self):
        """Close Redis connection."""
        await self._redis.close()

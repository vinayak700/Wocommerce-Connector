from __future__ import annotations
import pytest
import json
from src.cache.store import CacheStore

def test_cache_store_make_key(redis_stub):
    cache = CacheStore(redis=redis_stub)
    key1 = cache.make_key("orders", {"status": "pending"})
    key2 = cache.make_key("orders", {"status": "pending"})
    assert key1 == key2
    assert key1.startswith("woo:orders:")

@pytest.mark.asyncio
async def test_cache_store_get_miss(redis_stub):
    redis_stub.get.return_value = None
    cache = CacheStore(redis=redis_stub)
    result = await cache.get("test_key")
    assert result is None
    assert cache._misses == 1

@pytest.mark.asyncio
async def test_cache_store_set_and_get_roundtrip(redis_stub):
    redis_stub.get.return_value = json.dumps({"test": "data"}).encode()
    cache = CacheStore(redis=redis_stub)
    await cache.set("test_key", {"test": "data"})
    result = await cache.get("test_key")
    assert result == {"test": "data"}
    assert cache._hits == 1

@pytest.mark.asyncio
async def test_cache_store_disabled(redis_stub):
    cache = CacheStore(redis=redis_stub, enabled=False)
    await cache.set("test_key", {"test": "data"})
    result = await cache.get("test_key")
    assert result is None
    redis_stub.set.assert_not_called()

def test_cache_store_hit_rate(redis_stub):
    cache = CacheStore(redis=redis_stub)
    cache._hits = 3
    cache._misses = 1
    assert cache.hit_rate == 75.0

def test_cache_store_stats(redis_stub):
    cache = CacheStore(redis=redis_stub)
    cache._hits = 5
    cache._misses = 5
    stats = cache.stats
    assert stats["hits"] == 5
    assert stats["misses"] == 5
    assert stats["hit_rate"] == 50.0

from fastapi import APIRouter, Request
from src.models import HealthResponse
import time

router = APIRouter(tags=["system"])

@router.get("/health")
async def health(request: Request):
    return HealthResponse(status="ok", service=request.app.state.settings.app_name, checks={})

@router.get("/health/woocommerce")
async def woocommerce_health(request: Request):
    client = request.app.state.client
    try:
        connected = await client.check_connection()
        status = "ok" if connected else "degraded"
    except Exception:
        status = "degraded"
    return {"status": status, "woocommerce_url": request.app.state.settings.woo_base_url}

@router.get("/health/redis")
async def redis_health(request: Request):
    try:
        redis = request.app.state.redis
        await redis.ping()
        return {"status": "ok"}
    except Exception as e:
        return {"status": "degraded", "error": str(e)}

@router.get("/metrics")
async def metrics(request: Request):
    uptime_seconds = time.time() - request.app.state.start_time
    
    # Defaults
    cache_stats = {"hits": 0, "misses": 0, "hit_rate": 0.0}
    if hasattr(request.app.state, "cache") and hasattr(request.app.state.cache, "stats"):
        cache_stats = request.app.state.cache.stats
        
    circuit_breaker_state = "closed"
    circuit_breaker_trips = 0
    if hasattr(request.app.state, "circuit_breaker"):
        circuit_breaker_state = getattr(request.app.state.circuit_breaker, "state", "closed")
        circuit_breaker_trips = getattr(request.app.state.circuit_breaker, "total_trips", 0)
        
    tools_executed = getattr(request.app.state.executor, "_execution_count", 0) if hasattr(request.app.state, "executor") else 0
    
    client_metrics = request.app.state.client.metrics if hasattr(request.app.state, "client") else {}
    total_requests = client_metrics.get("requests", 0)
    avg_latency_ms = client_metrics.get("avg_latency_ms", 0.0)
    errors = client_metrics.get("errors", 0)
    
    rate_limit_state = await request.app.state.rate_limiter.get_state()
    
    return {
        "uptime_seconds": uptime_seconds,
        "total_requests": total_requests,
        "cache_hit_rate": cache_stats.get("hit_rate", 0.0),
        "avg_latency_ms": avg_latency_ms,
        "rate_limit_hits": rate_limit_state["tokens_rejected"],
        "circuit_breaker_state": circuit_breaker_state,
        "circuit_breaker_trips": circuit_breaker_trips,
        "tools_executed": tools_executed,
        "errors": errors
    }

"""Application configuration loaded from environment variables."""
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Central configuration for the WooCommerce Connector.
    
    All values are loaded from environment variables or .env file.
    """
    
    # WooCommerce Connection
    woo_base_url: str = ""
    woo_consumer_key: str = ""
    woo_consumer_secret: str = ""
    woo_api_version: str = "wc/v3"
    woo_timeout: int = 30  # seconds
    woo_ca_bundle: str = ""  # Optional CA certificate for local/private HTTPS stores
    
    # Redis
    redis_url: str = "redis://localhost:6379/0"
    
    # Cache
    cache_enabled: bool = True
    cache_ttl_orders: int = 300       # 5 minutes
    cache_ttl_products: int = 600     # 10 minutes
    cache_ttl_customers: int = 600    # 10 minutes
    cache_ttl_analytics: int = 900    # 15 minutes
    
    # Rate Limiter (Token Bucket)
    rate_limit_enabled: bool = True
    rate_limit_bucket_size: int = 25
    rate_limit_refill_rate: float = 10.0  # tokens per second
    rate_limit_max_wait: float = 5.0      # max seconds to wait for token
    
    # Circuit Breaker
    circuit_breaker_enabled: bool = True
    circuit_breaker_failure_threshold: int = 5
    circuit_breaker_recovery_timeout: int = 30  # seconds
    
    # Retry
    retry_max_attempts: int = 3
    retry_base_delay: float = 1.0
    retry_multiplier: float = 2.0
    retry_jitter: float = 0.25
    
    # App
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    app_name: str = "WooCommerce Connector"
    log_level: str = "info"
    
    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
        "extra": "ignore",
    }


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance. Use dependency injection in FastAPI."""
    return Settings()

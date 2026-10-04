# Architecture

## Request Flow

```text
Agent or operator
  -> MCP tool / REST endpoint
  -> validated operation and arguments
  -> Redis cache lookup
  -> circuit breaker
  -> rate-limited WooCommerce REST request
  -> bounded retry for transient failure or HTTP 429
  -> typed response and pagination metadata
```

The MCP server and REST API share the same tool registry, executor, WooCommerce client, and domain operations. Tool definitions describe merchant tasks rather than exposing arbitrary HTTP requests.

## Components

- `src/auth/woo_auth.py`: HTTP Basic authentication using WooCommerce consumer credentials.
- `src/woocommerce/client.py`: asynchronous HTTP client, TLS enforcement, retries, pagination-header preservation, and request metrics.
- `src/woocommerce/`: order, product, customer, and summary operations.
- `src/tools/`: MCP schemas and the allowlisted tool executor.
- `src/resilience/`: Redis-backed token bucket, retry policy, and circuit breaker.
- `src/cache/`: read-through cache with resource-specific TTLs.
- `src/api/`: direct REST endpoints and health/metrics routes.
- `src/mcp/server.py`: MCP stdio transport using the same executor as REST.

## Failure Behavior

- HTTP 429 and selected 5xx responses are retried within configured bounds; numeric `Retry-After` is honored up to the configured cap.
- Every upstream attempt obtains a rate-limit token. A local limiter timeout does not count as an upstream outage.
- A 404 is returned as a not-found result and does not open the circuit breaker.
- Cached list responses preserve WooCommerce pagination totals. Cache hits can be stale until TTL expiry.
- Non-loopback HTTP URLs are rejected before credentials are sent. Certificate verification is enabled; `WOO_CA_BUNDLE` may add trust for a private CA.

## Data and Security Boundaries

The connector uses one configured store per process and currently performs reads only. REST endpoints have no caller authentication; bind them to loopback for evaluation. WooCommerce responses can include personal data, so access control, field minimization, audit policy, and retention need a merchant-approved design before production use. An MCP client should receive only the tools and records needed for its workflow.

Low-stock and sales-summary calculations are intentionally capped at 100 records. They do not account for reservations, sales velocity, supplier lead time, or all pages in a large catalog. A `processing` order is not proof of dispatch or delivery, and `failed` does not identify the payment failure reason.

# Capabilities and Limits

## Available

- Search and retrieve WooCommerce orders; retrieve order notes and a customer's orders.
- Search and retrieve customers by ID, name, or email.
- Search and retrieve products by keyword, category, price, and stock status.
- Identify in-stock products at or below a quantity threshold and summarize a date range of orders.
- Call the same read operations through REST or the MCP stdio server.
- Authenticate using a WooCommerce consumer key and secret. HTTPS is required for non-loopback hosts; TLS certificate verification remains enabled.
- Apply bounded retries, `Retry-After` handling, a token-bucket rate limiter, a circuit breaker, and optional Redis caching.

## Not Available

- No writes: the connector cannot create or update products, orders, customers, payments, or inventory.
- No payment retry, refund, customer contact, shipment tracking, or delivery confirmation.
- No caller identity, role-based access control, tenant isolation, audit retention, or webhook-based freshness.
- Low-stock and sales-summary operations inspect at most 100 records. They are not complete for larger result sets and do not recommend replenishment.
- WooCommerce order status alone does not establish shipment or explain a payment failure.
- No merchant pilot or measured business impact is claimed.

The API is intended for a trusted local evaluation environment. A merchant deployment needs an access-control design, data-retention policy, operational monitoring, and agreed freshness requirements before exposure to users.

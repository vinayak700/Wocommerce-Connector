from __future__ import annotations
import logging

from src.config import Settings
from src.models import Customer, Order
from src.woocommerce.client import WooCommerceClient
from src.woocommerce.orders import OrderOperations

logger = logging.getLogger(__name__)


class CustomerOperations:
    """Customer operations against WooCommerce API."""

    def __init__(self, client: WooCommerceClient, settings: Settings, order_ops: 'OrderOperations | None' = None):
        self._client = client
        self._settings = settings
        self._cache_ttl = settings.cache_ttl_customers
        self._order_ops = order_ops

    @property
    def _orders(self) -> OrderOperations:
        """Lazy-load order operations to avoid circular dependency."""
        if self._order_ops is None:
            self._order_ops = OrderOperations(self._client, self._settings)
        return self._order_ops

    async def search(
        self,
        search: str | None = None,
        email: str | None = None,
        per_page: int = 10,
        page: int = 1,
    ) -> tuple[list[Customer], int]:
        """Search customers. Returns (customers, total_count)."""
        params = {"per_page": per_page, "page": page}
        if search:
            params["search"] = search
        if email:
            params["email"] = email

        data, headers = await self._client.get_with_headers(
            "customers", params, self._cache_ttl
        )
        customers = [Customer.model_validate(c) for c in data]
        total = int(headers.get("x-wp-total", len(customers)))
        return customers, total

    async def get(self, customer_id: int) -> Customer:
        """Get single customer by ID."""
        data = await self._client.get(
            f"customers/{customer_id}", cache_ttl=self._cache_ttl
        )
        return Customer.model_validate(data)

    async def get_orders(self, customer_id: int, status: str | None = None) -> list[Order]:
        """Get all orders for a specific customer."""
        orders, _ = await self._orders.search(
            customer_id=customer_id, status=status, per_page=100
        )
        return orders

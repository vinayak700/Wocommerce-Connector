from __future__ import annotations
import logging

from src.config import Settings
from src.models import Order
from src.woocommerce.client import WooCommerceClient

logger = logging.getLogger(__name__)


class OrderOperations:
    """Order operations against WooCommerce API."""

    def __init__(self, client: WooCommerceClient, settings: Settings):
        self._client = client
        self._cache_ttl = settings.cache_ttl_orders

    async def search(
        self,
        status: str | None = None,
        search: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        customer_id: int | None = None,
        per_page: int = 10,
        page: int = 1,
    ) -> tuple[list[Order], int]:
        """Search orders. Returns (orders, total_count)."""
        params = {"per_page": per_page, "page": page}
        if status:
            params["status"] = status
        if search:
            params["search"] = search
        if date_from:
            params["after"] = f"{date_from}T00:00:00"
        if date_to:
            params["before"] = f"{date_to}T23:59:59"
        if customer_id:
            params["customer"] = customer_id

        data, headers = await self._client.get_with_headers(
            "orders", params, self._cache_ttl
        )
        orders = [Order.model_validate(o) for o in data]
        total = int(headers.get("x-wp-total", len(orders)))
        return orders, total

    async def get(self, order_id: int) -> Order:
        """Get single order by ID."""
        data = await self._client.get(f"orders/{order_id}", cache_ttl=self._cache_ttl)
        return Order.model_validate(data)

    async def get_notes(self, order_id: int) -> list[dict]:
        """Get notes for an order."""
        return await self._client.get(
            f"orders/{order_id}/notes", cache_ttl=self._cache_ttl
        )

from __future__ import annotations
import logging

from src.config import Settings
from src.models import Product
from src.woocommerce.client import WooCommerceClient

logger = logging.getLogger(__name__)


class ProductOperations:
    """Product operations against WooCommerce API."""

    def __init__(self, client: WooCommerceClient, settings: Settings):
        self._client = client
        self._cache_ttl = settings.cache_ttl_products

    async def search(
        self,
        search: str | None = None,
        category: str | None = None,
        stock_status: str | None = None,
        min_price: str | None = None,
        max_price: str | None = None,
        per_page: int = 10,
        page: int = 1,
    ) -> tuple[list[Product], int]:
        """Search products. Returns (products, total_count)."""
        params = {"per_page": per_page, "page": page}
        if search:
            params["search"] = search
        if category:
            params["category"] = category
        if stock_status:
            params["stock_status"] = stock_status
        if min_price:
            params["min_price"] = min_price
        if max_price:
            params["max_price"] = max_price

        data, headers = await self._client.get_with_headers(
            "products", params, self._cache_ttl
        )
        products = [Product.model_validate(p) for p in data]
        total = int(headers.get("x-wp-total", len(products)))
        return products, total

    async def get(self, product_id: int) -> Product:
        """Get single product by ID."""
        data = await self._client.get(
            f"products/{product_id}", cache_ttl=self._cache_ttl
        )
        return Product.model_validate(data)

    async def get_low_stock(self, threshold: int = 10) -> list[Product]:
        """Get low stock products below a threshold."""
        # WooCommerce API doesn't allow filtering by quantity, so we fetch in-stock items
        # and filter them on the client side.
        products_data, _ = await self._client.get_with_headers(
            "products", {"stock_status": "instock", "per_page": 100}, self._cache_ttl
        )
        
        products = []
        for p in products_data:
            qty = p.get("stock_quantity")
            if qty is not None and isinstance(qty, int) and qty <= threshold:
                products.append(Product.model_validate(p))
                
        # Sort by stock quantity ascending
        products.sort(key=lambda x: x.stock_quantity if x.stock_quantity is not None else float('inf'))
        return products

from __future__ import annotations
"""Tool definitions for the WooCommerce connector.

Each tool is designed around a merchant question, not a raw API endpoint.
"""
from src.models import ToolDefinition, ToolParameter

def get_all_tools() -> list[ToolDefinition]:
    """Return all available tool definitions."""
    return [
        ToolDefinition(
            name="search_orders",
            description="Search or list WooCommerce orders by status, date range, customer, or keyword when you do not already have a specific order ID. Prefer get_order when an exact order ID is known.",
            parameters=[
                ToolParameter(name="status", type="string", description="Filter by order status", enum=["pending", "processing", "on-hold", "completed", "cancelled", "refunded", "failed"]),
                ToolParameter(name="search", type="string", description="Search by order number or customer name"),
                ToolParameter(name="date_from", type="string", description="Orders after this date (YYYY-MM-DD)"),
                ToolParameter(name="date_to", type="string", description="Orders before this date (YYYY-MM-DD)"),
                ToolParameter(name="customer_id", type="integer", description="Filter by specific customer ID"),
                ToolParameter(name="per_page", type="integer", description="Results per page (default 10, max 50)"),
                ToolParameter(name="page", type="integer", description="Page number"),
            ],
        ),
        ToolDefinition(
            name="get_order",
            description="Get complete details for a specific WooCommerce order by its ID. Always prefer this over search_orders when a specific order ID or number (e.g., #104) is known.",
            parameters=[
                ToolParameter(name="order_id", type="integer", description="The ID of the order to retrieve", required=True),
            ],
        ),
        ToolDefinition(
            name="get_order_notes",
            description="Get the notes and history for a specific WooCommerce order.",
            parameters=[
                ToolParameter(name="order_id", type="integer", description="The ID of the order", required=True),
            ],
        ),
        ToolDefinition(
            name="search_customers",
            description="Search WooCommerce customers by name or email.",
            parameters=[
                ToolParameter(name="search", type="string", description="Search by customer name or email"),
                ToolParameter(name="email", type="string", description="Filter by exact email address"),
                ToolParameter(name="per_page", type="integer", description="Results per page (default 10, max 50)"),
                ToolParameter(name="page", type="integer", description="Page number"),
            ],
        ),
        ToolDefinition(
            name="get_customer",
            description="Get complete details for a specific WooCommerce customer by ID.",
            parameters=[
                ToolParameter(name="customer_id", type="integer", description="The ID of the customer", required=True),
            ],
        ),
        ToolDefinition(
            name="get_customer_orders",
            description="Get all orders placed by a specific customer.",
            parameters=[
                ToolParameter(name="customer_id", type="integer", description="The ID of the customer", required=True),
                ToolParameter(name="status", type="string", description="Optional order status filter", enum=["pending", "processing", "on-hold", "completed", "cancelled", "refunded", "failed"]),
            ],
        ),
        ToolDefinition(
            name="search_products",
            description="Search WooCommerce products by keyword, numeric category ID, price range, or stock status. Prices are decimal amounts in the store currency (not cents); currency is omitted from product records, so do not assume USD/$.",
            parameters=[
                ToolParameter(name="search", type="string", description="Search by product name, description, SKU, or category name/keyword"),
                ToolParameter(name="category", type="string", description="Numeric WooCommerce category ID only (slugs or names return HTTP 400). Use the `search` parameter with a category name instead when the numeric ID is unknown."),
                ToolParameter(name="stock_status", type="string", description="Filter by stock status", enum=["instock", "outofstock", "onbackorder"]),
                ToolParameter(name="min_price", type="string", description="Minimum price filter in decimal store currency units"),
                ToolParameter(name="max_price", type="string", description="Maximum price filter in decimal store currency units"),
                ToolParameter(name="per_page", type="integer", description="Results per page (default 10, max 50)"),
                ToolParameter(name="page", type="integer", description="Page number"),
            ],
        ),
        ToolDefinition(
            name="get_product",
            description="Get complete details for a specific WooCommerce product by ID. Prices are decimal amounts in the store currency (not cents); currency is omitted from product records, so report amounts verbatim and do not assume USD/$.",
            parameters=[
                ToolParameter(name="product_id", type="integer", description="The ID of the product", required=True),
            ],
        ),
        ToolDefinition(
            name="get_low_stock_products",
            description="Scan up to the first 100 in-stock products and return those at or below a stock threshold. This is not a reorder recommendation; sales velocity and supplier lead time are not included.",
            parameters=[
                ToolParameter(name="threshold", type="integer", description="Include products with this many units or fewer (default 10)"),
            ],
        ),
        ToolDefinition(
            name="get_sales_summary",
            description="Summarize revenue, currency, order counts, averages, and top products for a date range. Analyzes at most 100 orders and sets is_complete=false for partial results. Report revenue using the returned currency (never assume USD/$).",
            parameters=[
                ToolParameter(name="date_from", type="string", description="Start date (YYYY-MM-DD)", required=True),
                ToolParameter(name="date_to", type="string", description="End date (YYYY-MM-DD)", required=True),
            ],
        ),
    ]

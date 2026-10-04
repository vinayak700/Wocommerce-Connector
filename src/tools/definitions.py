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
            description="Search WooCommerce orders by status, date range, customer, or keyword. Returns matching orders with key details.",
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
            description="Get complete details for a specific WooCommerce order by its ID.",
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
            description="Search WooCommerce products by keyword, category, price, or stock status.",
            parameters=[
                ToolParameter(name="search", type="string", description="Search by product name or keyword"),
                ToolParameter(name="category", type="string", description="Filter by category ID or slug"),
                ToolParameter(name="stock_status", type="string", description="Filter by stock status", enum=["instock", "outofstock", "onbackorder"]),
                ToolParameter(name="min_price", type="string", description="Minimum price filter"),
                ToolParameter(name="max_price", type="string", description="Maximum price filter"),
                ToolParameter(name="per_page", type="integer", description="Results per page (default 10, max 50)"),
                ToolParameter(name="page", type="integer", description="Page number"),
            ],
        ),
        ToolDefinition(
            name="get_product",
            description="Get complete details for a specific WooCommerce product by ID.",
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
            description="Summarize revenue, order counts, averages, and top products for a date range. Analyzes at most 100 orders and marks partial results.",
            parameters=[
                ToolParameter(name="date_from", type="string", description="Start date (YYYY-MM-DD)", required=True),
                ToolParameter(name="date_to", type="string", description="End date (YYYY-MM-DD)", required=True),
            ],
        ),
    ]

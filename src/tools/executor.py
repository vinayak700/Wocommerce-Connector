"""Executes tools by routing to WooCommerce operations."""
import time
import logging
from typing import Any
from src.models import ToolResult
from src.woocommerce.orders import OrderOperations
from src.woocommerce.products import ProductOperations
from src.woocommerce.customers import CustomerOperations

logger = logging.getLogger(__name__)

class ToolExecutor:
    """Executes tools by routing to WooCommerce operations."""
    
    def __init__(self, orders: OrderOperations, products: ProductOperations, customers: CustomerOperations):
        self._orders = orders
        self._products = products
        self._customers = customers
        self._execution_count = 0
    
    async def execute(self, tool_name: str, arguments: dict) -> ToolResult:
        """Execute a tool by name with given arguments."""
        start = time.monotonic()
        try:
            data = await self._dispatch(tool_name, arguments)
            elapsed = (time.monotonic() - start) * 1000
            self._execution_count += 1
            return ToolResult(
                tool_name=tool_name, success=True, data=data,
                execution_time_ms=round(elapsed, 2), cached=False,
            )
        except Exception as e:
            elapsed = (time.monotonic() - start) * 1000
            logger.error(f"Tool {tool_name} failed: {e}")
            return ToolResult(
                tool_name=tool_name, success=False, data=None,
                error=str(e), execution_time_ms=round(elapsed, 2),
            )
    
    async def _dispatch(self, tool_name: str, args: dict) -> Any:
        """Route tool name to the appropriate operation."""
        if tool_name == "search_orders":
            orders, total = await self._orders.search(**args)
            return {"orders": [o.model_dump() for o in orders], "total": total}
        elif tool_name == "get_order":
            order = await self._orders.get(args.get("order_id", 0))
            return order.model_dump()
        elif tool_name == "get_order_notes":
            notes = await self._orders.get_notes(args.get("order_id", 0))
            return {"notes": notes}
        elif tool_name == "search_customers":
            customers, total = await self._customers.search(**args)
            return {"customers": [c.model_dump() for c in customers], "total": total}
        elif tool_name == "get_customer":
            customer = await self._customers.get(args.get("customer_id", 0))
            return customer.model_dump()
        elif tool_name == "get_customer_orders":
            orders = await self._customers.get_orders(args.get("customer_id", 0), status=args.get("status"))
            return {"orders": [o.model_dump() for o in orders], "total": len(orders)}
        elif tool_name == "search_products":
            products, total = await self._products.search(**args)
            return {"products": [p.model_dump() for p in products], "total": total}
        elif tool_name == "get_product":
            product = await self._products.get(args.get("product_id", 0))
            return product.model_dump()
        elif tool_name == "get_low_stock_products":
            threshold = args.get("threshold", 10)
            products = await self._products.get_low_stock(threshold=threshold)
            return {"products": [p.model_dump() for p in products], "total": len(products)}
        elif tool_name == "get_sales_summary":
            # Fetch orders in date range
            date_from = args.get("date_from")
            date_to = args.get("date_to")
            
            # Fetching max 100 orders for summary computation to avoid heavy queries
            orders, total = await self._orders.search(date_from=date_from, date_to=date_to, per_page=100)
            
            total_revenue = 0.0
            status_counts = {}
            product_counts = {}
            currencies: set[str] = set()
            
            for o in orders:
                # Parse total safely
                try:
                    total_revenue += float(o.total or 0)
                except (ValueError, TypeError):
                    pass

                order_currency = getattr(o, "currency", None)
                if order_currency:
                    currencies.add(str(order_currency))
                    
                status = o.status or "unknown"
                status_counts[status] = status_counts.get(status, 0) + 1
                
                for item in o.line_items:
                    product_counts[item.name] = product_counts.get(item.name, 0) + item.quantity

            # Sort products by frequency
            top_products = [{"name": name, "quantity": qty} for name, qty in sorted(product_counts.items(), key=lambda x: x[1], reverse=True)[:5]]

            summary_currency = (
                next(iter(currencies))
                if len(currencies) == 1
                else ("MIXED" if len(currencies) > 1 else None)
            )
            summary: dict[str, Any] = {
                "date_from": date_from,
                "date_to": date_to,
                "currency": summary_currency,
                "total_revenue": round(total_revenue, 2),
                "order_count": len(orders),
                "orders_analyzed": len(orders),
                "total_orders": total,
                "is_complete": len(orders) >= total,
                "average_order_value": round(total_revenue / len(orders), 2) if orders else 0.0,
                "status_breakdown": status_counts,
                "top_products": top_products
            }
            if len(currencies) > 1:
                summary["currencies"] = sorted(currencies)
            return summary
        else:
            raise ValueError(f"Unknown tool: {tool_name}")

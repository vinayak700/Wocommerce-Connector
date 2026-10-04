from __future__ import annotations
from fastapi import APIRouter, Query, HTTPException, Request
from src.woocommerce.client import WooCommerceError, ResourceNotFound

router = APIRouter(prefix="/api", tags=["connector"])

@router.get("/orders")
async def list_orders(request: Request, status: str | None = None, search: str | None = None,
                      date_from: str | None = None, date_to: str | None = None,
                      per_page: int = Query(default=10, ge=1, le=50),
                      page: int = Query(default=1, ge=1)):
    try:
        orders_ops = request.app.state.orders
        orders, total = await orders_ops.search(status=status, search=search, date_from=date_from, date_to=date_to, per_page=per_page, page=page)
        return {"data": [o.model_dump() for o in orders], "total": total, "page": page, "per_page": per_page}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))

@router.get("/orders/{order_id}")
async def get_order(request: Request, order_id: int):
    try:
        orders_ops = request.app.state.orders
        order = await orders_ops.get(order_id)
        return order.model_dump()
    except ResourceNotFound:
        raise HTTPException(status_code=404, detail="Order not found")
    except WooCommerceError as e:
        raise HTTPException(status_code=502, detail=str(e))

@router.get("/orders/{order_id}/notes")
async def get_order_notes(request: Request, order_id: int):
    try:
        orders_ops = request.app.state.orders
        notes = await orders_ops.get_notes(order_id)
        return {"data": notes}
    except ResourceNotFound:
        raise HTTPException(status_code=404, detail="Order not found")
    except WooCommerceError as e:
        raise HTTPException(status_code=502, detail=str(e))

@router.get("/products")
async def list_products(request: Request, search: str | None = None, category: str | None = None,
                        stock_status: str | None = None, min_price: float | None = None, max_price: float | None = None,
                        per_page: int = Query(default=10, ge=1, le=50),
                        page: int = Query(default=1, ge=1)):
    try:
        products_ops = request.app.state.products
        products, total = await products_ops.search(
            search=search, category=category, stock_status=stock_status,
            min_price=str(min_price) if min_price is not None else None,
            max_price=str(max_price) if max_price is not None else None,
            per_page=per_page, page=page
        )
        return {"data": [p.model_dump() for p in products], "total": total, "page": page, "per_page": per_page}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))

@router.get("/products/{product_id}")
async def get_product(request: Request, product_id: int):
    try:
        products_ops = request.app.state.products
        product = await products_ops.get(product_id)
        return product.model_dump()
    except ResourceNotFound:
        raise HTTPException(status_code=404, detail="Product not found")
    except WooCommerceError as e:
        raise HTTPException(status_code=502, detail=str(e))

@router.get("/customers")
async def list_customers(request: Request, search: str | None = None, email: str | None = None,
                         per_page: int = Query(default=10, ge=1, le=50),
                         page: int = Query(default=1, ge=1)):
    try:
        customers_ops = request.app.state.customers
        customers, total = await customers_ops.search(search=search, email=email, per_page=per_page, page=page)
        return {"data": [c.model_dump() for c in customers], "total": total, "page": page, "per_page": per_page}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))

@router.get("/customers/{customer_id}")
async def get_customer(request: Request, customer_id: int):
    try:
        customers_ops = request.app.state.customers
        customer = await customers_ops.get(customer_id)
        return customer.model_dump()
    except ResourceNotFound:
        raise HTTPException(status_code=404, detail="Customer not found")
    except WooCommerceError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/customers/{customer_id}/orders")
async def get_customer_orders(request: Request, customer_id: int, status: str | None = None):
    try:
        customers_ops = request.app.state.customers
        orders = await customers_ops.get_orders(customer_id, status=status)
        return {"data": [o.model_dump() for o in orders]}
    except ResourceNotFound:
        raise HTTPException(status_code=404, detail="Customer not found")
    except WooCommerceError as e:
        raise HTTPException(status_code=502, detail=str(e))

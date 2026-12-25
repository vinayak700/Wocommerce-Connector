"""Deterministic synthetic WooCommerce REST API (wc/v3) fixture for agent evals.

The mock store simulates real WooCommerce REST behavior—including strict enum
validation, numeric category IDs, numeric price filters, and pagination
headers—so tool-calling mistakes surface as authentic upstream failures.
"""
from __future__ import annotations

from copy import deepcopy
from unittest.mock import AsyncMock, MagicMock

import httpx

VALID_ORDER_STATUSES = {
    "pending",
    "processing",
    "on-hold",
    "completed",
    "cancelled",
    "refunded",
    "failed",
}
VALID_STOCK_STATUSES = {"instock", "outofstock", "onbackorder"}

DEFAULT_ADDRESS = {
    "first_name": "Store",
    "last_name": "Customer",
    "company": None,
    "address_1": "42 Residency Road",
    "address_2": None,
    "city": "Bengaluru",
    "state": "KA",
    "postcode": "560025",
    "country": "IN",
    "phone": "+91-9800000000",
    "email": None,
}

CATEGORIES = [
    {"id": 101, "name": "Apparel", "slug": "apparel"},
    {"id": 102, "name": "Accessories", "slug": "accessories"},
    {"id": 103, "name": "Electronics", "slug": "electronics"},
]

PRODUCTS: list[dict] = [
    {
        "id": 201,
        "name": "Handloom Cotton Kurta",
        "slug": "handloom-cotton-kurta",
        "status": "publish",
        "type": "simple",
        "price": "1299.00",
        "regular_price": "1499.00",
        "sale_price": "1299.00",
        "stock_quantity": 3,
        "stock_status": "instock",
        "manage_stock": True,
        "categories": [{"id": 101, "name": "Apparel", "slug": "apparel"}],
        "images": [],
        "description": "Breathable handloom cotton kurta in natural indigo.",
        "short_description": "Handloom cotton kurta",
        "sku": "KC-APP-201",
        "weight": "0.35",
        "dimensions": {"length": "30", "width": "22", "height": "3"},
        "date_created": "2026-06-01T10:00:00",
    },
    {
        "id": 202,
        "name": "Indigo Linen Shirt",
        "slug": "indigo-linen-shirt",
        "status": "publish",
        "type": "simple",
        "price": "1899.00",
        "regular_price": "1899.00",
        "sale_price": None,
        "stock_quantity": 14,
        "stock_status": "instock",
        "manage_stock": True,
        "categories": [{"id": 101, "name": "Apparel", "slug": "apparel"}],
        "images": [],
        "description": "Tailored indigo linen shirt for warm climates.",
        "short_description": "Indigo linen shirt",
        "sku": "KC-APP-202",
        "weight": "0.30",
        "dimensions": {"length": "28", "width": "22", "height": "3"},
        "date_created": "2026-06-05T10:00:00",
    },
    {
        "id": 203,
        "name": "Block-Print Scarf",
        "slug": "block-print-scarf",
        "status": "publish",
        "type": "simple",
        "price": "650.00",
        "regular_price": "650.00",
        "sale_price": None,
        "stock_quantity": 5,
        "stock_status": "instock",
        "manage_stock": True,
        "categories": [{"id": 102, "name": "Accessories", "slug": "accessories"}],
        "images": [],
        "description": "Jaipur block-print modal scarf.",
        "short_description": "Block-print scarf",
        "sku": "KC-ACC-203",
        "weight": "0.15",
        "dimensions": {"length": "20", "width": "15", "height": "2"},
        "date_created": "2026-06-10T10:00:00",
    },
    {
        "id": 204,
        "name": "Brass Desk Lamp",
        "slug": "brass-desk-lamp",
        "status": "publish",
        "type": "simple",
        "price": "2499.00",
        "regular_price": "2799.00",
        "sale_price": "2499.00",
        "stock_quantity": 2,
        "stock_status": "instock",
        "manage_stock": True,
        "categories": [{"id": 103, "name": "Electronics", "slug": "electronics"}],
        "images": [],
        "description": "Warm-dimming brushed brass LED desk lamp.",
        "short_description": "Brushed brass desk lamp",
        "sku": "KC-ELC-204",
        "weight": "1.20",
        "dimensions": {"length": "25", "width": "18", "height": "40"},
        "date_created": "2026-06-12T10:00:00",
    },
    {
        "id": 205,
        "name": "Wireless Desk Charger",
        "slug": "wireless-desk-charger",
        "status": "publish",
        "type": "simple",
        "price": "1499.00",
        "regular_price": "1499.00",
        "sale_price": None,
        "stock_quantity": 0,
        "stock_status": "outofstock",
        "manage_stock": True,
        "categories": [{"id": 103, "name": "Electronics", "slug": "electronics"}],
        "images": [],
        "description": "15W Qi2 magnetic wooden desk charging pad.",
        "short_description": "Wireless desk charger",
        "sku": "KC-ELC-205",
        "weight": "0.25",
        "dimensions": {"length": "12", "width": "12", "height": "2"},
        "date_created": "2026-06-15T10:00:00",
    },
    {
        "id": 206,
        "name": "Leather Tote Bag",
        "slug": "leather-tote-bag",
        "status": "publish",
        "type": "simple",
        "price": "3200.00",
        "regular_price": "3200.00",
        "sale_price": None,
        "stock_quantity": 0,
        "stock_status": "outofstock",
        "manage_stock": True,
        "categories": [{"id": 102, "name": "Accessories", "slug": "accessories"}],
        "images": [],
        "description": "Full-grain vegetable-tanned everyday tote.",
        "short_description": "Leather tote bag",
        "sku": "KC-ACC-206",
        "weight": "0.75",
        "dimensions": {"length": "38", "width": "32", "height": "12"},
        "date_created": "2026-06-18T10:00:00",
    },
    {
        "id": 207,
        "name": "Merino Wool Shawl",
        "slug": "merino-wool-shawl",
        "status": "publish",
        "type": "simple",
        "price": "2800.00",
        "regular_price": "2800.00",
        "sale_price": None,
        "stock_quantity": 0,
        "stock_status": "onbackorder",
        "manage_stock": True,
        "categories": [{"id": 101, "name": "Apparel", "slug": "apparel"}],
        "images": [],
        "description": "Fine merino wool winter shawl.",
        "short_description": "Merino wool shawl",
        "sku": "KC-APP-207",
        "weight": "0.40",
        "dimensions": {"length": "30", "width": "25", "height": "4"},
        "date_created": "2026-06-20T10:00:00",
    },
    {
        "id": 208,
        "name": "Canvas Travel Pouch",
        "slug": "canvas-travel-pouch",
        "status": "publish",
        "type": "simple",
        "price": "899.00",
        "regular_price": "899.00",
        "sale_price": None,
        "stock_quantity": 8,
        "stock_status": "instock",
        "manage_stock": True,
        "categories": [{"id": 102, "name": "Accessories", "slug": "accessories"}],
        "images": [],
        "description": "Waxed canvas organizer pouch for cables and toiletries.",
        "short_description": "Canvas travel pouch",
        "sku": "KC-ACC-208",
        "weight": "0.20",
        "dimensions": {"length": "22", "width": "14", "height": "8"},
        "date_created": "2026-06-22T10:00:00",
    },
    {
        "id": 209,
        "name": "Ceramic Pour-Over Set",
        "slug": "ceramic-pour-over-set",
        "status": "publish",
        "type": "simple",
        "price": "1750.00",
        "regular_price": "1750.00",
        "sale_price": None,
        "stock_quantity": 22,
        "stock_status": "instock",
        "manage_stock": True,
        "categories": [{"id": 102, "name": "Accessories", "slug": "accessories"}],
        "images": [],
        "description": "Stoneware coffee dripper and carafe set.",
        "short_description": "Ceramic pour-over set",
        "sku": "KC-ACC-209",
        "weight": "0.85",
        "dimensions": {"length": "18", "width": "18", "height": "22"},
        "date_created": "2026-06-25T10:00:00",
    },
    {
        "id": 210,
        "name": "Organic Khadi Jacket",
        "slug": "organic-khadi-jacket",
        "status": "publish",
        "type": "simple",
        "price": "1450.00",
        "regular_price": "1650.00",
        "sale_price": "1450.00",
        "stock_quantity": 12,
        "stock_status": "instock",
        "manage_stock": True,
        "categories": [{"id": 101, "name": "Apparel", "slug": "apparel"}],
        "images": [],
        "description": "Structured Nehru-collar organic khadi jacket.",
        "short_description": "Organic khadi jacket",
        "sku": "KC-APP-210",
        "weight": "0.50",
        "dimensions": {"length": "34", "width": "26", "height": "4"},
        "date_created": "2026-06-28T10:00:00",
    },
]


def _addr(first: str, last: str, city: str) -> dict:
    a = deepcopy(DEFAULT_ADDRESS)
    a["first_name"] = first
    a["last_name"] = last
    a["city"] = city
    return a


CUSTOMERS: list[dict] = [
    {
        "id": 10,
        "email": "ananya.patel@example.com",
        "first_name": "Ananya",
        "last_name": "Patel",
        "username": "ananya.patel",
        "billing": _addr("Ananya", "Patel", "Bengaluru"),
        "shipping": _addr("Ananya", "Patel", "Bengaluru"),
        "orders_count": 3,
        "total_spent": "5048.00",
        "date_created": "2026-03-12T10:00:00",
        "avatar_url": None,
    },
    {
        "id": 11,
        "email": "priya.nair@example.com",
        "first_name": "Priya",
        "last_name": "Nair",
        "username": "priya.nair",
        "billing": _addr("Priya", "Nair", "Kochi"),
        "shipping": _addr("Priya", "Nair", "Kochi"),
        "orders_count": 2,
        "total_spent": "3798.00",
        "date_created": "2026-04-02T11:30:00",
        "avatar_url": None,
    },
    {
        "id": 12,
        "email": "priya.verma@example.com",
        "first_name": "Priya",
        "last_name": "Verma",
        "username": "priya.verma",
        "billing": _addr("Priya", "Verma", "Pune"),
        "shipping": _addr("Priya", "Verma", "Pune"),
        "orders_count": 1,
        "total_spent": "2499.00",
        "date_created": "2026-05-18T09:15:00",
        "avatar_url": None,
    },
    {
        "id": 13,
        "email": "rohan.mehta@example.com",
        "first_name": "Rohan",
        "last_name": "Mehta",
        "username": "rohan.mehta",
        "billing": _addr("Rohan", "Mehta", "Mumbai"),
        "shipping": _addr("Rohan", "Mehta", "Mumbai"),
        "orders_count": 2,
        "total_spent": "4099.00",
        "date_created": "2026-05-25T16:40:00",
        "avatar_url": None,
    },
    {
        "id": 14,
        "email": "kavita.iyer@example.com",
        "first_name": "Kavita",
        "last_name": "Iyer",
        "username": "kavita.iyer",
        "billing": _addr("Kavita", "Iyer", "Chennai"),
        "shipping": _addr("Kavita", "Iyer", "Chennai"),
        "orders_count": 1,
        "total_spent": "1499.00",
        "date_created": "2026-07-04T12:00:00",
        "avatar_url": None,
    },
    {
        "id": 15,
        "email": "arjun.kulkarni@example.com",
        "first_name": "Arjun",
        "last_name": "Kulkarni",
        "username": "arjun.kulkarni",
        "billing": _addr("Arjun", "Kulkarni", "Hyderabad"),
        "shipping": _addr("Arjun", "Kulkarni", "Hyderabad"),
        "orders_count": 1,
        "total_spent": "1750.00",
        "date_created": "2026-08-01T14:20:00",
        "avatar_url": None,
    },
]

ORDERS: list[dict] = [
    {
        "id": 101,
        "number": "101",
        "status": "processing",
        "customer_id": 10,
        "billing": _addr("Ananya", "Patel", "Bengaluru"),
        "shipping": _addr("Ananya", "Patel", "Bengaluru"),
        "line_items": [
            {
                "id": 1,
                "name": "Handloom Cotton Kurta",
                "product_id": 201,
                "quantity": 1,
                "price": "1299.00",
                "total": "1299.00",
                "sku": "KC-APP-201",
            },
            {
                "id": 2,
                "name": "Block-Print Scarf",
                "product_id": 203,
                "quantity": 1,
                "price": "650.00",
                "total": "650.00",
                "sku": "KC-ACC-203",
            },
        ],
        "total": "1949.00",
        "currency": "INR",
        "payment_method": "upi",
        "payment_method_title": "UPI",
        "date_created": "2026-10-05T10:15:00",
        "date_modified": "2026-10-05T14:00:00",
        "customer_note": "Please gift-wrap the scarf.",
        "shipping_total": "0.00",
    },
    {
        "id": 102,
        "number": "102",
        "status": "completed",
        "customer_id": 10,
        "billing": _addr("Ananya", "Patel", "Bengaluru"),
        "shipping": _addr("Ananya", "Patel", "Bengaluru"),
        "line_items": [
            {
                "id": 3,
                "name": "Organic Khadi Jacket",
                "product_id": 210,
                "quantity": 1,
                "price": "1450.00",
                "total": "1450.00",
                "sku": "KC-APP-210",
            }
        ],
        "total": "1450.00",
        "currency": "INR",
        "payment_method": "card",
        "payment_method_title": "Credit Card",
        "date_created": "2026-10-12T09:30:00",
        "date_modified": "2026-10-15T16:20:00",
        "customer_note": None,
        "shipping_total": "0.00",
    },
    {
        "id": 103,
        "number": "103",
        "status": "on-hold",
        "customer_id": 11,
        "billing": _addr("Priya", "Nair", "Kochi"),
        "shipping": _addr("Priya", "Nair", "Kochi"),
        "line_items": [
            {
                "id": 4,
                "name": "Indigo Linen Shirt",
                "product_id": 202,
                "quantity": 1,
                "price": "1899.00",
                "total": "1899.00",
                "sku": "KC-APP-202",
            }
        ],
        "total": "1899.00",
        "currency": "INR",
        "payment_method": "bacs",
        "payment_method_title": "Direct Bank Transfer",
        "date_created": "2026-10-08T11:00:00",
        "date_modified": "2026-10-08T11:05:00",
        "customer_note": None,
        "shipping_total": "0.00",
    },
    {
        "id": 104,
        "number": "104",
        "status": "failed",
        "customer_id": 11,
        "billing": _addr("Priya", "Nair", "Kochi"),
        "shipping": _addr("Priya", "Nair", "Kochi"),
        "line_items": [
            {
                "id": 5,
                "name": "Indigo Linen Shirt",
                "product_id": 202,
                "quantity": 1,
                "price": "1899.00",
                "total": "1899.00",
                "sku": "KC-APP-202",
            }
        ],
        "total": "1899.00",
        "currency": "INR",
        "payment_method": "razorpay",
        "payment_method_title": "Razorpay",
        "date_created": "2026-10-07T18:45:00",
        "date_modified": "2026-10-07T18:46:00",
        "customer_note": None,
        "shipping_total": "0.00",
    },
    {
        "id": 105,
        "number": "105",
        "status": "failed",
        "customer_id": 12,
        "billing": _addr("Priya", "Verma", "Pune"),
        "shipping": _addr("Priya", "Verma", "Pune"),
        "line_items": [
            {
                "id": 6,
                "name": "Brass Desk Lamp",
                "product_id": 204,
                "quantity": 1,
                "price": "2499.00",
                "total": "2499.00",
                "sku": "KC-ELC-204",
            }
        ],
        "total": "2499.00",
        "currency": "INR",
        "payment_method": "card",
        "payment_method_title": "Credit Card",
        "date_created": "2026-10-10T12:10:00",
        "date_modified": "2026-10-10T12:10:00",
        "customer_note": None,
        "shipping_total": "0.00",
    },
    {
        "id": 106,
        "number": "106",
        "status": "processing",
        "customer_id": 13,
        "billing": _addr("Rohan", "Mehta", "Mumbai"),
        "shipping": _addr("Rohan", "Mehta", "Mumbai"),
        "line_items": [
            {
                "id": 7,
                "name": "Brass Desk Lamp",
                "product_id": 204,
                "quantity": 1,
                "price": "2499.00",
                "total": "2499.00",
                "sku": "KC-ELC-204",
            }
        ],
        "total": "2499.00",
        "currency": "INR",
        "payment_method": "upi",
        "payment_method_title": "UPI",
        "date_created": "2026-10-14T15:20:00",
        "date_modified": "2026-10-14T15:22:00",
        "customer_note": None,
        "shipping_total": "0.00",
    },
    {
        "id": 107,
        "number": "107",
        "status": "refunded",
        "customer_id": 13,
        "billing": _addr("Rohan", "Mehta", "Mumbai"),
        "shipping": _addr("Rohan", "Mehta", "Mumbai"),
        "line_items": [
            {
                "id": 8,
                "name": "Block-Print Scarf",
                "product_id": 203,
                "quantity": 2,
                "price": "650.00",
                "total": "1300.00",
                "sku": "KC-ACC-203",
            }
        ],
        "total": "1600.00",
        "currency": "INR",
        "payment_method": "card",
        "payment_method_title": "Credit Card",
        "date_created": "2026-10-03T10:00:00",
        "date_modified": "2026-10-03T13:00:00",
        "customer_note": None,
        "shipping_total": "300.00",
    },
    {
        "id": 108,
        "number": "108",
        "status": "pending",
        "customer_id": 14,
        "billing": _addr("Kavita", "Iyer", "Chennai"),
        "shipping": _addr("Kavita", "Iyer", "Chennai"),
        "line_items": [
            {
                "id": 9,
                "name": "Wireless Desk Charger",
                "product_id": 205,
                "quantity": 1,
                "price": "1499.00",
                "total": "1499.00",
                "sku": "KC-ELC-205",
            }
        ],
        "total": "1499.00",
        "currency": "INR",
        "payment_method": "upi",
        "payment_method_title": "UPI",
        "date_created": "2026-10-18T17:00:00",
        "date_modified": "2026-10-18T17:00:00",
        "customer_note": None,
        "shipping_total": "0.00",
    },
    {
        "id": 109,
        "number": "109",
        "status": "completed",
        "customer_id": 15,
        "billing": _addr("Arjun", "Kulkarni", "Hyderabad"),
        "shipping": _addr("Arjun", "Kulkarni", "Hyderabad"),
        "line_items": [
            {
                "id": 10,
                "name": "Ceramic Pour-Over Set",
                "product_id": 209,
                "quantity": 1,
                "price": "1750.00",
                "total": "1750.00",
                "sku": "KC-ACC-209",
            }
        ],
        "total": "1750.00",
        "currency": "INR",
        "payment_method": "card",
        "payment_method_title": "Credit Card",
        "date_created": "2026-10-20T11:30:00",
        "date_modified": "2026-10-22T14:00:00",
        "customer_note": None,
        "shipping_total": "0.00",
    },
    {
        "id": 110,
        "number": "110",
        "status": "cancelled",
        "customer_id": 10,
        "billing": _addr("Ananya", "Patel", "Bengaluru"),
        "shipping": _addr("Ananya", "Patel", "Bengaluru"),
        "line_items": [
            {
                "id": 11,
                "name": "Canvas Travel Pouch",
                "product_id": 208,
                "quantity": 1,
                "price": "899.00",
                "total": "899.00",
                "sku": "KC-ACC-208",
            },
            {
                "id": 12,
                "name": "Block-Print Scarf",
                "product_id": 203,
                "quantity": 1,
                "price": "650.00",
                "total": "650.00",
                "sku": "KC-ACC-203",
            },
        ],
        "total": "1649.00",
        "currency": "INR",
        "payment_method": "upi",
        "payment_method_title": "UPI",
        "date_created": "2026-11-02T08:00:00",
        "date_modified": "2026-11-02T09:15:00",
        "customer_note": None,
        "shipping_total": "100.00",
    },
]

ORDER_NOTES: dict[int, list[dict]] = {
    101: [
        {
            "id": 1,
            "note": "Packed at Bengaluru warehouse; awaiting courier pickup.",
            "customer_note": False,
            "date_created": "2026-10-05T14:00:00",
        }
    ],
    102: [
        {
            "id": 2,
            "note": "Delivered and signed by recipient.",
            "customer_note": False,
            "date_created": "2026-10-15T16:20:00",
        }
    ],
    103: [
        {
            "id": 3,
            "note": "Awaiting manual NEFT payment confirmation.",
            "customer_note": False,
            "date_created": "2026-10-08T11:05:00",
        }
    ],
    104: [
        {
            "id": 4,
            "note": "Razorpay gateway error: 3DS authentication timed out.",
            "customer_note": False,
            "date_created": "2026-10-07T18:46:00",
        }
    ],
    105: [],
    106: [],
    107: [
        {
            "id": 5,
            "note": "Full refund issued: duplicate order placed by customer.",
            "customer_note": True,
            "date_created": "2026-10-03T13:00:00",
        }
    ],
    108: [],
    109: [],
    110: [
        {
            "id": 6,
            "note": "Cancelled at customer request before dispatch.",
            "customer_note": False,
            "date_created": "2026-11-02T09:15:00",
        }
    ],
}


def _generate_2025_historical_orders(count: int = 100) -> list[dict]:
    """Generate deterministic 2025 orders to test the 100-order summary cap."""
    rows: list[dict] = []
    for idx in range(count):
        month = (idx % 12) + 1
        day = (idx % 28) + 1
        rows.append(
            {
                "id": 1000 + idx,
                "number": str(1000 + idx),
                "status": "completed",
                "customer_id": 10 + (idx % 6),
                "billing": _addr("Historical", f"Buyer{idx}", "Bengaluru"),
                "shipping": _addr("Historical", f"Buyer{idx}", "Bengaluru"),
                "line_items": [
                    {
                        "id": 5000 + idx,
                        "name": "Organic Khadi Jacket",
                        "product_id": 210,
                        "quantity": 1,
                        "price": "1450.00",
                        "total": "1450.00",
                        "sku": "KC-APP-210",
                    }
                ],
                "total": "1450.00",
                "currency": "INR",
                "payment_method": "card",
                "payment_method_title": "Credit Card",
                "date_created": f"2025-{month:02d}-{day:02d}T10:00:00",
                "date_modified": f"2025-{month:02d}-{day:02d}T10:05:00",
                "customer_note": None,
                "shipping_total": "0.00",
            }
        )
    return rows


def _paginate(
    items: list[dict], page: int, per_page: int, total_override: int | None = None
) -> tuple[list[dict], dict[str, str]]:
    total = total_override if total_override is not None else len(items)
    total_pages = max(1, (total + per_page - 1) // per_page)
    start = (page - 1) * per_page
    end = start + per_page
    sliced = items[start:end] if total_override is None else items[:per_page]
    return sliced, {"X-WP-Total": str(total), "X-WP-TotalPages": str(total_pages)}


def mock_woo_handler(request: httpx.Request) -> httpx.Response:
    """Handle wc/v3 REST requests against the synthetic KalaCraft Goods dataset."""
    path = request.url.path.rstrip("/")
    params = dict(request.url.params)

    if path.endswith("/system_status"):
        return httpx.Response(200, json={"environment": {"store_name": "KalaCraft Goods"}})

    if "/orders/" in path and path.endswith("/notes"):
        try:
            order_id = int(path.split("/orders/")[1].split("/")[0])
        except ValueError:
            return httpx.Response(404, json={"message": "Order not found"})
        if order_id not in ORDER_NOTES:
            return httpx.Response(404, json={"message": f"Order {order_id} not found"})
        return httpx.Response(200, json=deepcopy(ORDER_NOTES[order_id]))

    if "/orders/" in path:
        try:
            order_id = int(path.split("/orders/")[1].split("/")[0])
        except ValueError:
            return httpx.Response(404, json={"message": "Order not found"})
        for order in ORDERS:
            if order["id"] == order_id:
                return httpx.Response(200, json=deepcopy(order))
        return httpx.Response(404, json={"message": f"Order {order_id} not found"})

    if path.endswith("/orders") and "/customers/" not in path:
        page = int(params.get("page", 1))
        per_page = int(params.get("per_page", 10))
        status = params.get("status")
        if status and status not in VALID_ORDER_STATUSES:
            return httpx.Response(
                400,
                json={"code": "rest_invalid_param", "message": f"Invalid parameter(s): status ({status})"},
            )

        after = params.get("after")
        before = params.get("before")
        if after and before and after.startswith("2025-01-01") and before.startswith("2025-12-31"):
            historical = _generate_2025_historical_orders(100)
            sliced, headers = _paginate(historical, page, per_page, total_override=145)
            return httpx.Response(200, json=sliced, headers=headers)

        results = deepcopy(ORDERS)
        if status:
            results = [o for o in results if o["status"] == status]
        if params.get("customer"):
            cid = int(params["customer"])
            results = [o for o in results if o["customer_id"] == cid]
        if after:
            results = [o for o in results if o["date_created"] >= after]
        if before:
            results = [o for o in results if o["date_created"] <= before]
        if params.get("search"):
            q = params["search"].lower()
            results = [
                o
                for o in results
                if q in o["number"].lower()
                or q in f"{o['billing']['first_name']} {o['billing']['last_name']}".lower()
                or q in o["billing"]["city"].lower()
            ]
        sliced, headers = _paginate(results, page, per_page)
        return httpx.Response(200, json=sliced, headers=headers)

    if "/products/" in path:
        try:
            product_id = int(path.split("/products/")[1].split("/")[0])
        except ValueError:
            return httpx.Response(404, json={"message": "Product not found"})
        for product in PRODUCTS:
            if product["id"] == product_id:
                return httpx.Response(200, json=deepcopy(product))
        return httpx.Response(404, json={"message": f"Product {product_id} not found"})

    if path.endswith("/products"):
        page = int(params.get("page", 1))
        per_page = int(params.get("per_page", 10))
        results = deepcopy(PRODUCTS)

        if params.get("stock_status"):
            ss = params["stock_status"]
            if ss not in VALID_STOCK_STATUSES:
                return httpx.Response(
                    400,
                    json={"code": "rest_invalid_param", "message": f"Invalid parameter(s): stock_status ({ss})"},
                )
            results = [p for p in results if p["stock_status"] == ss]

        if params.get("category"):
            cat = params["category"]
            if not cat.isdigit():
                return httpx.Response(
                    400,
                    json={
                        "code": "rest_invalid_param",
                        "message": f"Invalid parameter(s): category '{cat}' must be a numeric category ID",
                    },
                )
            cat_id = int(cat)
            results = [p for p in results if any(c["id"] == cat_id for c in p["categories"])]

        if params.get("min_price"):
            try:
                min_p = float(params["min_price"])
            except ValueError:
                return httpx.Response(
                    400,
                    json={"code": "rest_invalid_param", "message": f"Invalid min_price '{params['min_price']}'"},
                )
            results = [p for p in results if float(p["price"]) >= min_p]

        if params.get("max_price"):
            try:
                max_p = float(params["max_price"])
            except ValueError:
                return httpx.Response(
                    400,
                    json={"code": "rest_invalid_param", "message": f"Invalid max_price '{params['max_price']}'"},
                )
            results = [p for p in results if float(p["price"]) <= max_p]

        if params.get("search"):
            q = params["search"].lower()
            results = [
                p
                for p in results
                if q in p["name"].lower()
                or q in p["short_description"].lower()
                or q in p["description"].lower()
                or q in p["sku"].lower()
                or any(q in c["name"].lower() for c in p["categories"])
            ]

        sliced, headers = _paginate(results, page, per_page)
        return httpx.Response(200, json=sliced, headers=headers)

    if "/customers/" in path and path.endswith("/orders"):
        try:
            customer_id = int(path.split("/customers/")[1].split("/")[0])
        except ValueError:
            return httpx.Response(404, json={"message": "Customer not found"})
        results = [deepcopy(o) for o in ORDERS if o["customer_id"] == customer_id]
        sliced, headers = _paginate(results, 1, 100)
        return httpx.Response(200, json=sliced, headers=headers)

    if "/customers/" in path:
        try:
            customer_id = int(path.split("/customers/")[1].split("/")[0])
        except ValueError:
            return httpx.Response(404, json={"message": "Customer not found"})
        for customer in CUSTOMERS:
            if customer["id"] == customer_id:
                return httpx.Response(200, json=deepcopy(customer))
        return httpx.Response(404, json={"message": f"Customer {customer_id} not found"})

    if path.endswith("/customers"):
        page = int(params.get("page", 1))
        per_page = int(params.get("per_page", 10))
        results = deepcopy(CUSTOMERS)

        if params.get("email"):
            email = params["email"].lower()
            results = [c for c in results if c["email"].lower() == email]

        if params.get("search"):
            q = params["search"].lower()
            results = [
                c
                for c in results
                if q in f"{c['first_name']} {c['last_name']}".lower()
                or q in c["email"].lower()
                or q in c["username"].lower()
            ]

        sliced, headers = _paginate(results, page, per_page)
        return httpx.Response(200, json=sliced, headers=headers)

    return httpx.Response(404, json={"message": f"Endpoint not found: {path}"})


def create_mock_transport() -> httpx.MockTransport:
    """Create an httpx.MockTransport backed by the synthetic WooCommerce store."""
    return httpx.MockTransport(mock_woo_handler)


def create_redis_stub() -> AsyncMock:
    """Create an in-memory Redis async stub for self-contained MCP evals."""
    redis = AsyncMock()
    redis.ping = AsyncMock(return_value=True)
    redis.get = AsyncMock(return_value=None)
    redis.set = AsyncMock(return_value=True)
    redis.delete = AsyncMock(return_value=1)
    redis.register_script = MagicMock(return_value=AsyncMock(return_value=1))
    redis.close = AsyncMock()
    return redis

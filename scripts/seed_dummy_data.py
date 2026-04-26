import json
import os
import urllib.error
import urllib.request
from typing import cast

from typing_extensions import TypedDict

from backend.models.context import CustomerRecord, OrderRecord, ProductRecord


BASE_URL = os.getenv("APP_BASE_URL", "http://127.0.0.1:8000")


class SeedCustomer(TypedDict):
    name: str
    email: str
    segment: str
    status: str


class SeedOrder(TypedDict):
    customer_email: str
    items: list[str]
    total: float
    status: str


class SeedProduct(TypedDict):
    name: str
    sku: str
    price: float
    category: str | None
    description: str | None
    attributes: dict[str, str]
    tags: list[str]
    sync_to_woocommerce: bool


class CustomerListResponse(TypedDict):
    items: list[CustomerRecord]


class ProductListResponse(TypedDict):
    items: list[ProductRecord]


class OrderListResponse(TypedDict):
    items: list[OrderRecord]


class CreateOrderPayload(TypedDict):
    customer_id: str
    items: list[str]
    total: float
    status: str


class SeedSummary(TypedDict):
    base_url: str
    created_customers: int
    created_orders: int
    created_products: int


OrderSignature = tuple[str, tuple[str, ...], float, str]


CUSTOMERS: list[SeedCustomer] = [
    {
        "name": "Priya Nair",
        "email": "priya.nair@example.com",
        "segment": "vip",
        "status": "active",
    },
    {
        "name": "Owen Carter",
        "email": "owen.carter@example.com",
        "segment": "growth",
        "status": "active",
    },
    {
        "name": "Leah Morgan",
        "email": "leah.morgan@example.com",
        "segment": "at-risk",
        "status": "active",
    },
]

ORDERS: list[SeedOrder] = [
    {
        "customer_email": "priya.nair@example.com",
        "items": ["Executive Headset", "Desk Dock"],
        "total": 318.0,
        "status": "completed",
    },
    {
        "customer_email": "priya.nair@example.com",
        "items": ["Ergo Keyboard"],
        "total": 129.0,
        "status": "completed",
    },
    {
        "customer_email": "owen.carter@example.com",
        "items": ["Starter Lighting Kit"],
        "total": 84.5,
        "status": "completed",
    },
    {
        "customer_email": "leah.morgan@example.com",
        "items": ["Skin Reset Bundle"],
        "total": 96.0,
        "status": "completed",
    },
]

PRODUCTS: list[SeedProduct] = [
    {
        "name": "Northstar Focus Lamp",
        "sku": "NS-LAMP-100",
        "price": 72.0,
        "category": None,
        "description": None,
        "attributes": {"brightness": "1100 lumens", "finish": "graphite", "modes": "3"},
        "tags": ["lighting", "desk", "focus"],
        "sync_to_woocommerce": False,
    },
    {
        "name": "Summit USB-C Dock",
        "sku": "SUMMIT-DOCK-200",
        "price": 139.0,
        "category": None,
        "description": None,
        "attributes": {"ports": "8", "video": "dual 4K", "power": "100W passthrough"},
        "tags": ["connectivity", "workspace", "usb-c"],
        "sync_to_woocommerce": False,
    },
]


def request_json(method: str, path: str, payload: dict[str, object] | None = None) -> dict[str, object]:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )

    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            response_payload = json.loads(response.read().decode("utf-8"))
            if not isinstance(response_payload, dict):
                raise RuntimeError(f"{method} {path} returned a non-object JSON payload.")
            return cast(dict[str, object], response_payload)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"{method} {path} failed with {exc.code}: {body}") from exc


def list_customers() -> list[CustomerRecord]:
    response = cast(CustomerListResponse, request_json("GET", "/api/crm/customers"))
    return response["items"]


def list_products() -> list[ProductRecord]:
    response = cast(ProductListResponse, request_json("GET", "/api/pim/products"))
    return response["items"]


def list_orders() -> list[OrderRecord]:
    response = cast(OrderListResponse, request_json("GET", "/api/crm/orders"))
    return response["items"]


def create_customer(payload: SeedCustomer) -> CustomerRecord:
    return cast(CustomerRecord, request_json("POST", "/api/crm/customers", dict(payload)))


def create_order(payload: CreateOrderPayload) -> None:
    request_json("POST", "/api/crm/orders", dict(payload))


def onboard_product(payload: SeedProduct) -> None:
    request_json("POST", "/api/agent/products/onboard", dict(payload))


def main() -> None:
    existing_customers = list_customers()
    existing_products = list_products()
    existing_orders = list_orders()

    customer_by_email: dict[str, CustomerRecord] = {customer["email"]: customer for customer in existing_customers}
    product_skus: set[str] = {product["sku"] for product in existing_products}
    order_signatures: set[OrderSignature] = {
        (
            order["customer_id"],
            tuple(order["items"]),
            round(order["total"], 2),
            order["status"],
        )
        for order in existing_orders
    }

    created_customers = 0
    created_orders = 0
    created_products = 0

    for customer in CUSTOMERS:
        if customer["email"] in customer_by_email:
            continue
        created = create_customer(customer)
        customer_by_email[created["email"]] = created
        created_customers += 1

    for order in ORDERS:
        customer = customer_by_email[order["customer_email"]]
        signature = (
            customer["id"],
            tuple(order["items"]),
            round(float(order["total"]), 2),
            order["status"],
        )
        if signature in order_signatures:
            continue

        create_order(
            {
                "customer_id": customer["id"],
                "items": order["items"],
                "total": order["total"],
                "status": order["status"],
            },
        )
        order_signatures.add(signature)
        created_orders += 1

    for product in PRODUCTS:
        if product["sku"] in product_skus:
            continue
        onboard_product(product)
        product_skus.add(product["sku"])
        created_products += 1

    summary: SeedSummary = {
        "base_url": BASE_URL,
        "created_customers": created_customers,
        "created_orders": created_orders,
        "created_products": created_products,
    }
    print(
        json.dumps(
            summary,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

from datetime import datetime, timedelta, timezone
from typing import cast

from backend.models.context import CustomerAnalysis, CustomerMetrics, CustomerRecord, OrderRecord
from backend.models.customer import Customer, CustomerCreate
from backend.models.order import Order, OrderCreate
from backend.services.ai_service import ai_service
from database.db import get_database


def parse_iso_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


class CRMService:
    def __init__(self) -> None:
        self.database = get_database

    def list_customers(self) -> list[CustomerRecord]:
        collection = self.database().collection("customers")
        return cast(list[CustomerRecord], list(collection.find({}, {"_id": 0}).sort("created_at", -1)))

    def list_orders(self, customer_id: str | None = None) -> list[OrderRecord]:
        collection = self.database().collection("orders")
        query: dict[str, object] = {"customer_id": customer_id} if customer_id else {}
        return cast(list[OrderRecord], list(collection.find(query, {"_id": 0}).sort("placed_at", -1)))

    def get_customer(self, customer_id: str) -> CustomerRecord | None:
        collection = self.database().collection("customers")
        return cast(CustomerRecord | None, collection.find_one({"id": customer_id}, {"_id": 0}))

    def create_customer(self, payload: CustomerCreate) -> CustomerRecord:
        collection = self.database().collection("customers")

        if collection.find_one({"email": payload.email}):
            raise ValueError("A customer with this email already exists.")

        customer = Customer(**payload.model_dump())
        insert_doc = customer.model_dump()
        collection.insert_one(insert_doc)
        return cast(CustomerRecord, {key: value for key, value in insert_doc.items() if key != "_id"})

    def get_orders_for_customer(self, customer_id: str) -> list[OrderRecord]:
        return self.list_orders(customer_id=customer_id)

    def create_order(self, payload: OrderCreate) -> OrderRecord:
        customer = self.get_customer(payload.customer_id)
        if not customer:
            raise ValueError("Customer not found.")

        collection = self.database().collection("orders")
        order = Order(**payload.model_dump())
        insert_doc = order.model_dump()
        collection.insert_one(insert_doc)

        self.database().collection("customers").update_one(
            {"id": payload.customer_id},
            {"$set": {"last_order_at": insert_doc["placed_at"]}},
        )

        return cast(OrderRecord, {key: value for key, value in insert_doc.items() if key != "_id"})

    def build_customer_metrics(self, customer_id: str) -> CustomerMetrics:
        orders = self.get_orders_for_customer(customer_id)
        total_spend = round(sum(order["total"] for order in orders), 2)
        order_count = len(orders)
        average_order_value = round(total_spend / order_count, 2) if order_count else 0.0
        last_order_at = orders[0]["placed_at"] if orders else None

        days_since_last_order = None
        parsed_last_order = parse_iso_date(last_order_at)
        if parsed_last_order is not None:
            days_since_last_order = (datetime.now(timezone.utc) - parsed_last_order).days

        return {
            "order_count": order_count,
            "total_spend": total_spend,
            "average_order_value": average_order_value,
            "last_order_at": last_order_at,
            "days_since_last_order": days_since_last_order if days_since_last_order is not None else 999,
        }

    def analyze_customer(self, customer_id: str) -> CustomerAnalysis:
        customer = self.get_customer(customer_id)
        if not customer:
            raise ValueError("Customer not found.")

        orders = self.get_orders_for_customer(customer_id)
        metrics = self.build_customer_metrics(customer_id)
        insight = ai_service.generate_customer_insight(customer, metrics, orders)

        return {
            "customer": customer,
            "metrics": metrics,
            "orders": orders,
            "insight": insight,
        }

    def seed_demo_data(self) -> None:
        customers_collection = self.database().collection("customers")
        orders_collection = self.database().collection("orders")

        if customers_collection.count_documents({}) > 0:
            return

        now = datetime.now(timezone.utc).replace(microsecond=0)

        customers = [
            Customer(name="Sarah Johnson", email="sarah@example.com", segment="vip", status="active"),
            Customer(name="David Lee", email="david@example.com", segment="growth", status="active"),
            Customer(name="Maya Patel", email="maya@example.com", segment="at-risk", status="active"),
        ]

        customer_docs = [customer.model_dump() for customer in customers]
        customer_docs[0]["last_order_at"] = (now - timedelta(days=12)).isoformat()
        customer_docs[1]["last_order_at"] = (now - timedelta(days=34)).isoformat()
        customer_docs[2]["last_order_at"] = (now - timedelta(days=72)).isoformat()
        customers_collection.insert_many(customer_docs)

        orders = [
            Order(customer_id=customer_docs[0]["id"], items=["Wireless Headset", "Laptop Stand"], total=249.0),
            Order(customer_id=customer_docs[0]["id"], items=["USB-C Dock"], total=119.0),
            Order(customer_id=customer_docs[1]["id"], items=["Ergonomic Chair"], total=399.0),
            Order(customer_id=customer_docs[2]["id"], items=["Skin Care Bundle"], total=89.0),
        ]

        order_docs = [order.model_dump() for order in orders]
        order_docs[0]["placed_at"] = (now - timedelta(days=12)).isoformat()
        order_docs[1]["placed_at"] = (now - timedelta(days=48)).isoformat()
        order_docs[2]["placed_at"] = (now - timedelta(days=34)).isoformat()
        order_docs[3]["placed_at"] = (now - timedelta(days=72)).isoformat()
        orders_collection.insert_many(order_docs)


crm_service = CRMService()

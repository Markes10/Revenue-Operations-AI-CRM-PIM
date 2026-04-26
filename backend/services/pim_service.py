from datetime import datetime, timezone
from typing import Any, Mapping, cast

from backend.models.context import ProductRecord, ProductSearchMetadata
from backend.models.product import Product, ProductCreate, ProductUpdate
from backend.services.ai_service import ai_service
from backend.services.embedding_service import embedding_service
from database.db import get_database
from embeddings.vector_store import vector_store


class PIMService:
    def __init__(self) -> None:
        self.database = get_database

    def list_products(self) -> list[ProductRecord]:
        collection = self.database().collection("products")
        return cast(list[ProductRecord], list(collection.find({}, {"_id": 0}).sort("created_at", -1)))

    def get_product(self, product_id: str) -> ProductRecord | None:
        collection = self.database().collection("products")
        return cast(ProductRecord | None, collection.find_one({"id": product_id}, {"_id": 0}))

    def create_product(
        self,
        payload: ProductCreate | Mapping[str, Any],
        auto_describe: bool = True,
    ) -> ProductRecord:
        data = payload.model_dump() if isinstance(payload, ProductCreate) else dict(payload)
        data.pop("sync_to_woocommerce", None)
        collection = self.database().collection("products")

        if collection.find_one({"sku": data["sku"]}):
            raise ValueError("A product with this SKU already exists.")

        if auto_describe and not data.get("description"):
            data["description"] = ai_service.generate_product_description(data)

        if not data.get("category"):
            data["category"] = self.suggest_category(data)

        product = Product(**data)
        insert_doc = product.model_dump()
        collection.insert_one(insert_doc)

        # PyMongo adds `_id` to the inserted dict in-place, so strip it before returning
        # the product through FastAPI responses or downstream services.
        response_doc = {key: value for key, value in insert_doc.items() if key != "_id"}
        response_product = cast(ProductRecord, response_doc)
        self._store_embedding(response_product)
        return response_product

    def update_product(self, product_id: str, payload: ProductUpdate) -> ProductRecord:
        existing = self.get_product(product_id)
        if not existing:
            raise ValueError("Product not found.")

        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            raise ValueError("No product changes were provided.")

        if "sku" in updates and updates["sku"] != existing["sku"]:
            duplicate = self.database().collection("products").find_one({"sku": updates["sku"]})
            if duplicate:
                raise ValueError("A product with this SKU already exists.")

        merged: dict[str, object] = {
            **existing,
            **updates,
            "updated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        }
        product = Product.model_validate(merged)
        update_doc = product.model_dump()

        self.database().collection("products").update_one(
            {"id": product_id},
            {"$set": update_doc},
        )

        updated_product = cast(ProductRecord, update_doc)
        self._store_embedding(updated_product)
        return updated_product

    def _store_embedding(self, product: ProductRecord) -> None:
        searchable_text = self.build_searchable_text(product)
        embedding = embedding_service.embed_text(searchable_text)
        metadata: ProductSearchMetadata = {
            "id": product["id"],
            "name": product["name"],
            "sku": product["sku"],
            "category": product.get("category"),
            "price": product.get("price"),
            "description": product.get("description"),
        }
        vector_store.upsert_product_embedding(
            product_id=product["id"],
            embedding=embedding,
            searchable_text=searchable_text,
            metadata=metadata,
        )

    def build_searchable_text(self, product: ProductRecord) -> str:
        attributes = " ".join(f"{key} {value}" for key, value in product.get("attributes", {}).items())
        tags = " ".join(product.get("tags", []))
        parts = [
            product["name"],
            product.get("category") or "",
            product.get("description") or "",
            attributes,
            tags,
        ]
        return " ".join(parts).strip()

    def suggest_category(self, product: Mapping[str, Any]) -> str:
        content = " ".join(
            [
                product.get("name", ""),
                " ".join(product.get("tags", [])),
                " ".join(str(value) for value in product.get("attributes", {}).values()),
            ]
        ).lower()

        rules = {
            "Electronics": ["laptop", "headset", "keyboard", "monitor", "dock", "charger", "usb"],
            "Furniture": ["chair", "desk", "table", "shelf"],
            "Fashion": ["shirt", "shoe", "jacket", "bag"],
            "Health & Beauty": ["skin", "beauty", "care", "wellness", "supplement"],
            "Home": ["kitchen", "lamp", "decor", "bedding"],
        }

        for category, keywords in rules.items():
            if any(keyword in content for keyword in keywords):
                return category
        return "General Merchandise"

    def seed_demo_products(self) -> None:
        collection = self.database().collection("products")
        if collection.count_documents({}) > 0:
            return

        sample_products = [
            ProductCreate(
                name="ProSound Wireless Headset",
                sku="PS-WH-001",
                price=149.0,
                category="Electronics",
                description="Wireless over-ear headset designed for clear calls, long wear comfort, and focused remote work.",
                attributes={"battery": "30 hours", "connectivity": "Bluetooth 5.3", "weight": "240g"},
                tags=["audio", "remote work", "premium"],
            ),
            ProductCreate(
                name="FlexDesk Laptop Stand",
                sku="FD-LS-002",
                price=59.0,
                category="Electronics",
                description="Adjustable aluminum laptop stand that improves posture and airflow for hybrid work setups.",
                attributes={"material": "aluminum", "foldable": "yes", "max_size": "16 inch"},
                tags=["desk setup", "ergonomic"],
            ),
            ProductCreate(
                name="GlowCare Skin Bundle",
                sku="GC-SB-003",
                price=89.0,
                category="Health & Beauty",
                description="A daily skin care bundle with cleanser, serum, and moisturizer for a simple glow routine.",
                attributes={"bundle_items": "3", "skin_type": "normal to dry"},
                tags=["beauty", "bundle", "daily routine"],
            ),
        ]

        for product in sample_products:
            self.create_product(product, auto_describe=False)


pim_service = PIMService()

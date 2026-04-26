from collections.abc import Mapping
from typing import Literal, NotRequired, TypedDict, cast

import httpx

from backend.config import get_settings


class SyncableProduct(TypedDict):
    name: str
    sku: str
    price: float
    description: NotRequired[str | None]
    category: NotRequired[str | None]


class WooCommerceCategoryPayload(TypedDict):
    name: str


class WooCommerceProductPayload(TypedDict):
    name: str
    type: Literal["simple"]
    regular_price: str
    description: str
    sku: str
    categories: list[WooCommerceCategoryPayload]


class MockSyncResult(TypedDict):
    status: Literal["mocked"]
    woocommerce_id: str
    permalink: str
    message: str


class SyncedResult(TypedDict):
    status: Literal["synced"]
    woocommerce_id: str | None
    permalink: str | None


class SkippedSyncResult(TypedDict):
    status: Literal["skipped"]
    message: str


class ErrorSyncResult(TypedDict):
    status: Literal["error"]
    message: str


WooCommerceSyncResult = MockSyncResult | SyncedResult | SkippedSyncResult | ErrorSyncResult


class WooCommerceClient:
    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def configured(self) -> bool:
        return bool(
            self.settings.woocommerce_base_url
            and self.settings.woocommerce_consumer_key
            and self.settings.woocommerce_consumer_secret
        )

    def api_base_url(self) -> str:
        base_url = self.settings.woocommerce_base_url.rstrip("/")
        if not base_url:
            return ""
        if base_url.endswith("/wp-json/wc/v3"):
            return base_url
        return f"{base_url}/wp-json/wc/v3"

    def _mock_sync(self, product: SyncableProduct) -> MockSyncResult:
        slug = product["name"].strip().lower().replace(" ", "-")
        return {
            "status": "mocked",
            "woocommerce_id": f"mock-{product['sku']}",
            "permalink": f"https://demo-store.local/product/{slug}",
            "message": "WooCommerce credentials are missing, so the sync was mocked for demo use.",
        }

    def _normalize_sync_response(self, body: Mapping[str, object]) -> SyncedResult:
        woocommerce_id = body.get("id")
        permalink = body.get("permalink")
        return {
            "status": "synced",
            "woocommerce_id": None if woocommerce_id is None else str(woocommerce_id),
            "permalink": permalink if isinstance(permalink, str) else None,
        }

    def _coerce_response_body(self, raw_body: object) -> Mapping[str, object]:
        if isinstance(raw_body, Mapping):
            return cast(Mapping[str, object], raw_body)

        empty_body: dict[str, object] = {}
        return empty_body

    def sync_product(self, product: SyncableProduct) -> WooCommerceSyncResult:
        if not self.configured:
            if self.settings.demo_mode:
                return self._mock_sync(product)
            return {
                "status": "skipped",
                "message": "WooCommerce credentials are not configured. Product saved locally only.",
            }

        payload: WooCommerceProductPayload = {
            "name": product["name"],
            "type": "simple",
            "regular_price": str(product["price"]),
            "description": product.get("description") or "",
            "sku": product["sku"],
            "categories": [{"name": product.get("category") or "General Merchandise"}],
        }

        endpoint = f"{self.api_base_url()}/products"

        try:
            response = httpx.post(
                endpoint,
                auth=(
                    self.settings.woocommerce_consumer_key,
                    self.settings.woocommerce_consumer_secret,
                ),
                json=payload,
                timeout=self.settings.request_timeout_seconds,
            )
            response.raise_for_status()
            raw_body = response.json()
            body = self._coerce_response_body(raw_body)
            return self._normalize_sync_response(body)
        except Exception as exc:
            return {
                "status": "error",
                "message": str(exc),
            }


woocommerce_client = WooCommerceClient()

from typing import Literal

from pydantic import BaseModel, Field

from backend.models.product import Product


class ProductOnboardingSyncStatus(BaseModel):
    status: Literal["mocked", "synced", "skipped", "error"]
    message: str | None = None
    woocommerce_id: str | None = None
    permalink: str | None = None


class ProductOnboardingResult(BaseModel):
    workflow: Literal["product-onboarding-agent"] = "product-onboarding-agent"
    product: Product
    steps: list[str] = Field(default_factory=list)
    sync_status: ProductOnboardingSyncStatus

"""Shared Pydantic models for the backend domain."""

from backend.models.agent import ProductOnboardingResult, ProductOnboardingSyncStatus
from backend.models.context import (
    ChatContext,
    ChatResponsePayload,
    CustomerAnalysis,
    CustomerDecisionResult,
    CustomerListResponse,
    CustomerMetrics,
    CustomerRecommendation,
    CustomerRecommendationRecord,
    CustomerRecord,
    DecisionSuggestionContext,
    OrderRecord,
    OverviewContext,
    OrderListResponse,
    ProductRecord,
    ProductSearchMetadata,
    ProductSearchResult,
)
from backend.models.customer import Customer, CustomerCreate
from backend.models.order import Order, OrderCreate
from backend.models.product import Product, ProductCreate, ProductUpdate

__all__ = [
    "Customer",
    "CustomerCreate",
    "Order",
    "OrderCreate",
    "Product",
    "ProductCreate",
    "ProductUpdate",
    "ProductOnboardingResult",
    "ProductOnboardingSyncStatus",
    "CustomerRecord",
    "OrderRecord",
    "ProductRecord",
    "CustomerMetrics",
    "CustomerRecommendation",
    "CustomerRecommendationRecord",
    "CustomerListResponse",
    "ProductSearchMetadata",
    "ProductSearchResult",
    "OverviewContext",
    "ChatContext",
    "CustomerAnalysis",
    "DecisionSuggestionContext",
    "CustomerDecisionResult",
    "OrderListResponse",
    "ChatResponsePayload",
]

from typing import Any, Literal

from typing_extensions import TypedDict


class CustomerRecord(TypedDict):
    id: str
    name: str
    email: str
    segment: str
    status: str
    created_at: str
    last_order_at: str | None


class OrderRecord(TypedDict):
    id: str
    customer_id: str
    items: list[str]
    total: float
    status: str
    placed_at: str


class ProductRecord(TypedDict):
    id: str
    name: str
    sku: str
    price: float
    category: str | None
    description: str | None
    attributes: dict[str, Any]
    tags: list[str]
    created_at: str
    updated_at: str


class CustomerMetrics(TypedDict):
    order_count: int
    total_spend: float
    average_order_value: float
    last_order_at: str | None
    days_since_last_order: int


class CustomerRecommendation(TypedDict):
    action: str
    priority: Literal["high", "medium", "low"]
    reason: str


class CustomerRecommendationRecord(TypedDict):
    customer: CustomerRecord
    metrics: CustomerMetrics
    recommendation: CustomerRecommendation


class ProductSearchMetadata(TypedDict, total=False):
    id: str
    name: str
    sku: str
    category: str | None
    price: float | None
    description: str | None


class ProductSearchResult(TypedDict):
    product_id: str
    score: float
    metadata: ProductSearchMetadata
    searchable_text: str


class OverviewContext(TypedDict):
    customer_count: int
    order_count: int
    product_count: int


class ChatContext(TypedDict, total=False):
    overview: OverviewContext
    customers: list[CustomerRecord]
    orders: list[OrderRecord]
    products: list[ProductRecord]
    customer_recommendations: list[CustomerRecommendationRecord]
    search_results: list[ProductSearchResult]


class CustomerAnalysis(TypedDict):
    customer: CustomerRecord
    metrics: CustomerMetrics
    orders: list[OrderRecord]
    insight: str


class DecisionSuggestionContext(TypedDict):
    customer: CustomerRecord
    metrics: CustomerMetrics
    recommendation: CustomerRecommendation


class CustomerDecisionResult(TypedDict):
    customer: CustomerRecord
    metrics: CustomerMetrics
    recommendation: CustomerRecommendation
    summary: str


class CustomerListResponse(TypedDict):
    items: list[CustomerRecord]


class OrderListResponse(TypedDict):
    items: list[OrderRecord]


class ChatResponsePayload(TypedDict):
    message: str
    answer: str
    context: ChatContext

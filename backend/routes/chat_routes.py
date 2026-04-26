from pydantic import BaseModel, Field
from fastapi import APIRouter

from backend.models.context import (
    ChatContext,
    ChatResponsePayload,
    CustomerRecommendationRecord,
)
from backend.services.ai_service import ai_service
from backend.services.crm_service import crm_service
from backend.services.decision_service import decision_service
from backend.services.embedding_service import embedding_service
from backend.services.pim_service import pim_service
from embeddings.vector_store import vector_store

router = APIRouter(prefix="/chat", tags=["AI Assistant"])

CRM_KEYWORDS = {"customer", "customers", "order", "orders", "crm", "buyer", "buyers", "account", "accounts"}
PRODUCT_KEYWORDS = {
    "product",
    "products",
    "catalog",
    "inventory",
    "pim",
    "sku",
    "onboard",
    "onboarding",
}
RECOMMENDATION_KEYWORDS = {
    "recommend",
    "recommendation",
    "decision",
    "discount",
    "retention",
    "churn",
    "risk",
    "reactivate",
    "win-back",
}
SEARCH_KEYWORDS = {"search", "similar", "find", "match", "matches"}


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=2)


def recommendation_sort_key(item: CustomerRecommendationRecord) -> tuple[int, int, float]:
    priority_rank = {"high": 2, "medium": 1, "low": 0}
    return (
        priority_rank.get(item["recommendation"]["priority"], 0),
        item["metrics"]["days_since_last_order"],
        item["metrics"]["total_spend"],
    )


def build_customer_recommendations(limit: int = 3) -> list[CustomerRecommendationRecord]:
    recommendations: list[CustomerRecommendationRecord] = []

    for customer in crm_service.list_customers():
        metrics = crm_service.build_customer_metrics(customer["id"])
        recommendation = decision_service.build_recommendation(metrics)
        recommendations.append(
            {
                "customer": customer,
                "metrics": metrics,
                "recommendation": recommendation,
            }
        )

    recommendations.sort(key=recommendation_sort_key, reverse=True)
    return recommendations[:limit]


def build_context(message: str) -> ChatContext:
    lowered = message.lower()
    customers = crm_service.list_customers()
    orders = crm_service.list_orders()
    products = pim_service.list_products()

    context: ChatContext = {
        "overview": {
            "customer_count": len(customers),
            "order_count": len(orders),
            "product_count": len(products),
        }
    }

    if any(keyword in lowered for keyword in CRM_KEYWORDS | RECOMMENDATION_KEYWORDS):
        context["customers"] = customers[:5]
        context["orders"] = orders[:8]
        context["customer_recommendations"] = build_customer_recommendations()

    if any(keyword in lowered for keyword in PRODUCT_KEYWORDS):
        context["products"] = products[:6]

    if any(keyword in lowered for keyword in SEARCH_KEYWORDS):
        query_embedding = embedding_service.embed_text(message)
        context["search_results"] = vector_store.search(query_embedding, 3)

    if len(context) == 1:
        context["customers"] = customers[:3]
        context["products"] = products[:3]
        context["customer_recommendations"] = build_customer_recommendations()

    return context


@router.post("/message")
def chat(payload: ChatRequest) -> ChatResponsePayload:
    context = build_context(payload.message)
    answer = ai_service.chat(payload.message, context)
    return {
        "message": payload.message,
        "answer": answer,
        "context": context,
    }

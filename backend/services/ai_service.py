from collections.abc import Mapping
from importlib import import_module
from typing import Any, Literal, Protocol, cast

from backend.config import get_settings
from backend.models.context import (
    ChatContext,
    CustomerMetrics,
    CustomerRecord,
    CustomerRecommendationRecord,
    DecisionSuggestionContext,
    OrderRecord,
    OverviewContext,
    ProductRecord,
    ProductSearchResult,
)
from backend.utils.prompts import (
    chat_system_prompt,
    customer_insight_prompt,
    decision_prompt,
    product_description_prompt,
)
from typing_extensions import TypedDict


class GroqChatMessage(TypedDict):
    role: Literal["system", "user"]
    content: str


class GroqCompletionMessage(Protocol):
    content: str | None


class GroqCompletionChoice(Protocol):
    message: GroqCompletionMessage


class GroqChatCompletion(Protocol):
    choices: list[GroqCompletionChoice]


class GroqCompletionsAPI(Protocol):
    def create(
        self,
        *,
        model: str,
        temperature: float,
        max_tokens: int,
        messages: list[GroqChatMessage],
    ) -> GroqChatCompletion: ...


class GroqChatAPI(Protocol):
    completions: GroqCompletionsAPI


class GroqClientProtocol(Protocol):
    chat: GroqChatAPI


class GroqConstructor(Protocol):
    def __call__(self, *, api_key: str) -> GroqClientProtocol: ...


def load_groq_constructor() -> GroqConstructor | None:
    try:
        groq_module = import_module("groq")
    except ImportError:  # pragma: no cover - optional runtime dependency
        return None

    groq_constructor = getattr(groq_module, "Groq", None)
    if groq_constructor is None or not callable(groq_constructor):
        return None

    return cast(GroqConstructor, groq_constructor)


class AIService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.client: GroqClientProtocol | None = None
        self.provider_name = "mock"
        groq_constructor = load_groq_constructor()

        if self.settings.groq_api_key and groq_constructor is not None:
            try:
                self.client = groq_constructor(api_key=self.settings.groq_api_key)
                self.provider_name = "groq"
            except Exception:
                self.client = None
                self.provider_name = "mock"

    def _complete(self, system_prompt: str, user_prompt: str) -> str | None:
        if self.client is None:
            return None

        try:
            completion = self.client.chat.completions.create(
                model=self.settings.groq_model,
                temperature=0.2,
                max_tokens=400,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            if not completion.choices:
                return None

            content = completion.choices[0].message.content
            if not isinstance(content, str):
                return None

            return content.strip()
        except Exception:
            return None

    def _rule_based_chat(self, message: str, context: ChatContext) -> str:
        lowered = message.lower()
        overview: OverviewContext = context.get(
            "overview",
            {"customer_count": 0, "order_count": 0, "product_count": 0},
        )
        customers: list[CustomerRecord] = context.get("customers", [])
        products: list[ProductRecord] = context.get("products", [])
        recommendations: list[CustomerRecommendationRecord] = context.get("customer_recommendations", [])
        search_results: list[ProductSearchResult] = context.get("search_results", [])

        if any(keyword in lowered for keyword in ["churn", "risk", "retention", "reactivate", "win-back"]):
            if recommendations:
                top = recommendations[0]
                customer = top["customer"]
                metrics = top["metrics"]
                recommendation = top["recommendation"]
                return (
                    f"{customer['name']} is the highest churn-risk customer right now. "
                    f"They have {metrics['order_count']} orders, ${metrics['total_spend']:.2f} in spend, "
                    f"and their last order was {metrics['days_since_last_order']} days ago. "
                    f"Next step: {recommendation['action']}"
                )

        if search_results:
            top = search_results[0]
            response = (
                f"Top catalog match: {top['metadata'].get('name', 'Unknown product')} "
                f"(SKU {top['metadata'].get('sku', 'n/a')}) at {round(top['score'] * 100)}% similarity."
            )
            if len(search_results) > 1:
                runner_up = search_results[1]["metadata"].get("name", "another product")
                response += f" The next closest match is {runner_up}."
            return response

        if any(keyword in lowered for keyword in ["product", "catalog", "inventory", "sku", "onboard"]) and products:
            newest = products[0]
            return (
                f"The catalog currently has {overview.get('product_count', len(products))} products. "
                f"The newest visible record is {newest['name']} in {newest.get('category') or 'General Merchandise'} "
                f"with SKU {newest['sku']}."
            )

        if any(keyword in lowered for keyword in ["customer", "order", "crm", "account", "buyer"]):
            if recommendations:
                top = recommendations[0]
                return (
                    f"There are {overview.get('customer_count', len(customers))} customers and "
                    f"{overview.get('order_count', 0)} tracked orders in the CRM. "
                    f"Highest-priority action: {top['customer']['name']} should receive this next step: "
                    f"{top['recommendation']['action']}"
                )

        if recommendations:
            top = recommendations[0]
            return (
                f"The workspace is live with {overview.get('customer_count', 0)} customers, "
                f"{overview.get('order_count', 0)} orders, and {overview.get('product_count', 0)} products. "
                f"Right now the strongest next action is for {top['customer']['name']}: "
                f"{top['recommendation']['action']}"
            )

        return (
            f"Assistant summary for: {message}. "
            f"The platform currently has {overview.get('customer_count', 0)} customers, "
            f"{overview.get('order_count', 0)} orders, and {overview.get('product_count', 0)} products available."
        )

    def chat(self, message: str, context: ChatContext) -> str:
        lowered = message.lower()
        structured_keywords = [
            "customer",
            "customers",
            "order",
            "orders",
            "crm",
            "catalog",
            "product",
            "products",
            "inventory",
            "search",
            "similar",
            "find",
            "churn",
            "risk",
            "retention",
            "reactivate",
            "win-back",
            "recommend",
            "decision",
            "summary",
            "next action",
        ]
        should_use_structured_response = any(keyword in lowered for keyword in structured_keywords)

        if should_use_structured_response:
            return self._rule_based_chat(message, context)

        response = self._complete(chat_system_prompt(), f"Message: {message}\nContext: {context}")
        if response:
            return response
        return self._rule_based_chat(message, context)

    def generate_product_description(self, product: Mapping[str, Any]) -> str:
        response = self._complete(
            "You write persuasive but factual ecommerce catalog copy.",
            product_description_prompt(
                product_name=product.get("name", ""),
                category=product.get("category", ""),
                attributes=product.get("attributes", {}),
                tags=product.get("tags", []),
            ),
        )
        if response:
            return response

        attributes = product.get("attributes", {})
        tag_text = ", ".join(product.get("tags", [])) or "everyday use"
        category = product.get("category") or "general merchandise"
        feature_text = ", ".join(f"{key}: {value}" for key, value in attributes.items()) or "balanced performance"
        return (
            f"{product.get('name')} is a {category.lower()} product designed for {tag_text}. "
            f"It highlights {feature_text}, making it a strong fit for stores that want a clear, useful product story."
        )

    def generate_customer_insight(
        self,
        customer: CustomerRecord,
        metrics: CustomerMetrics,
        orders: list[OrderRecord],
    ) -> str:
        response = self._complete(
            "You are a CRM analyst focused on retention and growth.",
            customer_insight_prompt(customer, metrics, orders),
        )
        if response:
            return response

        if metrics["order_count"] >= 3 and metrics["days_since_last_order"] <= 30:
            return f"{customer['name']} is a repeat buyer with healthy recency. A loyalty reward or upsell offer is likely to perform well."
        if metrics["days_since_last_order"] > 45:
            return f"{customer['name']} shows churn risk due to inactivity. A reactivation email or limited-time discount is recommended."
        return f"{customer['name']} is building purchase history. Personalized follow-up with relevant products can increase conversion."

    def generate_decision_suggestion(self, context: DecisionSuggestionContext) -> str:
        response = self._complete(
            "You convert CRM signals into direct business actions.",
            decision_prompt(context),
        )
        if response:
            return response

        recommendation = context.get("recommendation", {})
        metrics = context.get("metrics", {})
        return (
            f"Priority {recommendation.get('priority', 'medium')}: {recommendation.get('action', 'Review account')}. "
            f"This is based on {metrics.get('order_count', 0)} orders and total spend of ${metrics.get('total_spend', 0):.2f}."
        )


ai_service = AIService()

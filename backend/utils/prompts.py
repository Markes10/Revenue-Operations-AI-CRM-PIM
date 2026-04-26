from collections.abc import Mapping, Sequence


def chat_system_prompt() -> str:
    return (
        "You are the AI assistant for a combined CRM and PIM platform. "
        "Answer with practical business guidance grounded in the provided customer, order, "
        "product, search, and recommendation context. If data is missing, say so clearly."
    )


def product_description_prompt(
    product_name: str,
    category: str,
    attributes: Mapping[str, object],
    tags: list[str],
) -> str:
    return (
        f"Write a concise ecommerce product description for '{product_name}'. "
        f"Category: {category or 'general merchandise'}. "
        f"Attributes: {attributes}. Tags: {tags}. "
        "Focus on business value, use natural language, and keep it under 90 words."
    )


def customer_insight_prompt(
    customer: Mapping[str, object],
    metrics: Mapping[str, object],
    orders: Sequence[Mapping[str, object]],
) -> str:
    return (
        f"Review this CRM customer profile: {customer}. "
        f"Metrics: {metrics}. Orders: {orders}. "
        "Provide a compact insight about loyalty, sales potential, churn risk, and next best action."
    )


def decision_prompt(context: Mapping[str, object]) -> str:
    return (
        f"Given the following CRM/PIM business context: {context}. "
        "Recommend one action, assign a priority, and explain the reason in plain business language."
    )

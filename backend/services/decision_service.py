from backend.models.context import (
    CustomerDecisionResult,
    CustomerMetrics,
    CustomerRecommendation,
    DecisionSuggestionContext,
)
from backend.services.ai_service import ai_service
from backend.services.crm_service import crm_service


class DecisionService:
    def build_recommendation(self, metrics: CustomerMetrics) -> CustomerRecommendation:
        if metrics["order_count"] == 0:
            return {
                "action": "Start a welcome journey with a first-purchase incentive and curated starter products.",
                "priority": "medium",
                "reason": "The customer has not placed an order yet, so an onboarding sequence is the next best action.",
            }

        if metrics["days_since_last_order"] > 60:
            return {
                "action": "Launch a win-back campaign with a 15% discount and curated products.",
                "priority": "high",
                "reason": "The customer has not ordered recently and is at elevated churn risk.",
            }

        if metrics["order_count"] >= 2 and metrics["total_spend"] >= 300:
            return {
                "action": "Offer a loyalty reward and suggest a premium upsell bundle.",
                "priority": "high",
                "reason": "The customer has repeat purchases and strong lifetime value potential.",
            }

        return {
            "action": "Send a personalized follow-up email featuring related products.",
            "priority": "medium",
                "reason": "The account is active but still building purchase momentum.",
            }

    def recommend_customer_action(self, customer_id: str) -> CustomerDecisionResult:
        analysis = crm_service.analyze_customer(customer_id)
        customer = analysis["customer"]
        metrics = analysis["metrics"]
        recommendation = self.build_recommendation(metrics)

        summary_context: DecisionSuggestionContext = {
            "customer": customer,
            "metrics": metrics,
            "recommendation": recommendation,
        }
        summary = ai_service.generate_decision_suggestion(
            summary_context
        )

        return {
            "customer": customer,
            "metrics": metrics,
            "recommendation": recommendation,
            "summary": summary,
        }


decision_service = DecisionService()

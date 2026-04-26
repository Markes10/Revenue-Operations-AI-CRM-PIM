from fastapi import APIRouter, HTTPException, status

from backend.models.agent import ProductOnboardingResult
from backend.models.product import ProductCreate
from backend.services.agent_service import agent_service

router = APIRouter(prefix="/agent", tags=["AI Agent"])


@router.post(
    "/products/onboard",
    response_model=ProductOnboardingResult,
    status_code=status.HTTP_201_CREATED,
)
def run_product_onboarding_agent(payload: ProductCreate) -> ProductOnboardingResult:
    try:
        return agent_service.automate_product_onboarding(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

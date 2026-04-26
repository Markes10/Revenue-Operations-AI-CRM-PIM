from fastapi import APIRouter, HTTPException, Query, status
from typing_extensions import TypedDict

from backend.models.context import (
    CustomerAnalysis,
    CustomerDecisionResult,
    CustomerRecord,
    OrderRecord,
)
from backend.models.customer import CustomerCreate
from backend.models.order import OrderCreate
from backend.services.crm_service import crm_service
from backend.services.decision_service import decision_service

router = APIRouter(prefix="/crm", tags=["CRM"])


class CustomerListResponse(TypedDict):
    items: list[CustomerRecord]


class OrderListResponse(TypedDict):
    items: list[OrderRecord]


@router.get("/customers")
def list_customers() -> CustomerListResponse:
    return {"items": crm_service.list_customers()}


@router.get("/customers/{customer_id}")
def get_customer(customer_id: str) -> CustomerRecord:
    customer = crm_service.get_customer(customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")
    return customer


@router.post("/customers", status_code=status.HTTP_201_CREATED)
def create_customer(payload: CustomerCreate) -> CustomerRecord:
    try:
        return crm_service.create_customer(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/orders")
def list_orders(customer_id: str | None = Query(default=None)) -> OrderListResponse:
    return {"items": crm_service.list_orders(customer_id=customer_id)}


@router.post("/orders", status_code=status.HTTP_201_CREATED)
def create_order(payload: OrderCreate) -> OrderRecord:
    try:
        return crm_service.create_order(payload)
    except ValueError as exc:
        status_code = 404 if "not found" in str(exc).lower() else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc


@router.get("/customers/{customer_id}/insight")
def customer_insight(customer_id: str) -> CustomerAnalysis:
    try:
        return crm_service.analyze_customer(customer_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/customers/{customer_id}/decision")
def customer_decision(customer_id: str) -> CustomerDecisionResult:
    try:
        return decision_service.recommend_customer_action(customer_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

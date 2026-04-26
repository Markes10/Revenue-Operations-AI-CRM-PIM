from fastapi import APIRouter, HTTPException, status
from typing_extensions import TypedDict

from backend.models.context import ProductRecord
from backend.models.product import ProductCreate, ProductUpdate
from backend.services.pim_service import pim_service

router = APIRouter(prefix="/pim", tags=["PIM"])


class ProductListResponse(TypedDict):
    items: list[ProductRecord]


@router.get("/products")
def list_products() -> ProductListResponse:
    return {"items": pim_service.list_products()}


@router.get("/products/{product_id}")
def get_product(product_id: str) -> ProductRecord:
    product = pim_service.get_product(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found.")
    return product


@router.post("/products", status_code=status.HTTP_201_CREATED)
def create_product(payload: ProductCreate) -> ProductRecord:
    try:
        return pim_service.create_product(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/products/{product_id}")
def update_product(product_id: str, payload: ProductUpdate) -> ProductRecord:
    try:
        return pim_service.update_product(product_id, payload)
    except ValueError as exc:
        status_code = 404 if "not found" in str(exc).lower() else 400
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc

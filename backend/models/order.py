from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class OrderBase(BaseModel):
    customer_id: str
    items: list[str] = Field(default_factory=list)
    total: float = Field(..., ge=0)
    status: str = "completed"


class OrderCreate(OrderBase):
    pass


class Order(OrderBase):
    id: str = Field(default_factory=lambda: str(uuid4()))
    placed_at: str = Field(default_factory=utc_now_iso)

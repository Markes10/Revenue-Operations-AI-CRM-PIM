from pydantic import BaseModel, Field
from fastapi import APIRouter
from typing_extensions import TypedDict

from backend.config import get_settings
from backend.models.context import ProductSearchResult
from backend.services.embedding_service import embedding_service
from embeddings.vector_store import vector_store

settings = get_settings()
router = APIRouter(prefix="/search", tags=["Semantic Search"])


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=2)
    limit: int = Field(default=settings.default_search_limit, ge=1, le=20)
    minimum_score: float = Field(default=0.1, ge=0.0, le=1.0)


class SearchResponse(TypedDict):
    query: str
    items: list[ProductSearchResult]


@router.post("/products")
def semantic_search(payload: SearchRequest) -> SearchResponse:
    embedding = embedding_service.embed_text(payload.query)
    return {
        "query": payload.query,
        "items": vector_store.search(embedding, payload.limit, payload.minimum_score),
    }

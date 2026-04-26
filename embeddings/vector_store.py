from typing import TypedDict, cast

from backend.models.context import ProductSearchMetadata, ProductSearchResult
from math import sqrt

from database.db import get_database


def cosine_similarity(vector_a: list[float], vector_b: list[float]) -> float:
    if not vector_a or not vector_b or len(vector_a) != len(vector_b):
        return 0.0

    numerator = sum(left * right for left, right in zip(vector_a, vector_b))
    magnitude_a = sqrt(sum(value * value for value in vector_a))
    magnitude_b = sqrt(sum(value * value for value in vector_b))

    if magnitude_a == 0 or magnitude_b == 0:
        return 0.0

    return numerator / (magnitude_a * magnitude_b)


class StoredEmbeddingDocument(TypedDict):
    product_id: str
    embedding: list[float]
    searchable_text: str
    metadata: ProductSearchMetadata


class VectorStore:
    def __init__(self) -> None:
        self.collection_name = "product_embeddings"

    def upsert_product_embedding(
        self,
        product_id: str,
        embedding: list[float],
        searchable_text: str,
        metadata: ProductSearchMetadata,
    ) -> None:
        collection = get_database().collection(self.collection_name)
        collection.update_one(
            {"product_id": product_id},
            {
                "$set": {
                    "product_id": product_id,
                    "embedding": embedding,
                    "searchable_text": searchable_text,
                    "metadata": metadata,
                }
            },
            upsert=True,
        )

    def search(
        self,
        query_embedding: list[float],
        limit: int = 5,
        min_score: float = 0.0,
    ) -> list[ProductSearchResult]:
        collection = get_database().collection(self.collection_name)
        documents = cast(list[StoredEmbeddingDocument], list(collection.find({}, {"_id": 0})))
        ranked: list[ProductSearchResult] = []

        for document in documents:
            score = cosine_similarity(query_embedding, document.get("embedding", []))
            if score < min_score:
                continue
            ranked.append(
                {
                    "product_id": document["product_id"],
                    "score": round(score, 4),
                    "metadata": document.get("metadata", {}),
                    "searchable_text": document.get("searchable_text", ""),
                }
            )

        ranked.sort(key=lambda item: item["score"], reverse=True)
        return ranked[:limit]


vector_store = VectorStore()

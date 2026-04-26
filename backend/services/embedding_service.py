import re
from importlib import import_module
from math import sqrt
from typing import Any, Protocol, cast

from backend.config import get_settings


class EmbeddingVector(Protocol):
    def tolist(self) -> list[float]: ...


class EmbeddingModelProtocol(Protocol):
    def encode(
        self,
        sentences: str,
        *,
        normalize_embeddings: bool = True,
        convert_to_numpy: bool = True,
    ) -> EmbeddingVector: ...


class SentenceTransformerConstructor(Protocol):
    def __call__(self, model_name_or_path: str, *args: Any, **kwargs: Any) -> EmbeddingModelProtocol: ...


def load_sentence_transformer() -> SentenceTransformerConstructor | None:
    try:
        sentence_transformers_module = import_module("sentence_transformers")
    except ImportError:  # pragma: no cover - optional heavy dependency
        return None

    sentence_transformer = getattr(sentence_transformers_module, "SentenceTransformer", None)
    if sentence_transformer is None or not callable(sentence_transformer):
        return None

    return cast(SentenceTransformerConstructor, sentence_transformer)


class EmbeddingService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._model: EmbeddingModelProtocol | None = None
        self._sentence_transformer = load_sentence_transformer()
        self._load_attempted = False
        self._backend_name = (
            self.settings.embedding_model_name if self._sentence_transformer is not None else "hash-fallback"
        )

    def _load_model(self) -> None:
        if self._load_attempted:
            return

        self._load_attempted = True

        if self._sentence_transformer is None:
            self._backend_name = "hash-fallback"
            return

        try:
            self._model = self._sentence_transformer(self.settings.embedding_model_name)
            self._backend_name = self.settings.embedding_model_name
        except Exception:
            self._backend_name = "hash-fallback"
            self._model = None

    @property
    def backend_name(self) -> str:
        return self._backend_name

    def embed_text(self, text: str) -> list[float]:
        self._load_model()
        cleaned_text = (text or "").strip()

        if self._model is not None:
            vector = self._model.encode(
                cleaned_text,
                normalize_embeddings=True,
                convert_to_numpy=True,
            )
            return [float(value) for value in vector.tolist()]

        return self._hash_embedding(cleaned_text)

    def _hash_embedding(self, text: str, dimensions: int = 96) -> list[float]:
        vector = [0.0] * dimensions
        tokens = re.findall(r"[a-zA-Z0-9]+", text.lower())

        if not tokens:
            return vector

        for token in tokens:
            for index, character in enumerate(token):
                slot = (ord(character) + index * 31 + len(token) * 17) % dimensions
                vector[slot] += 1.0

        norm = sqrt(sum(value * value for value in vector))
        if norm == 0:
            return vector
        return [value / norm for value in vector]


embedding_service = EmbeddingService()

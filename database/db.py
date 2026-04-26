import logging
from collections.abc import Iterable, Iterator, Mapping, Sequence
from importlib import import_module
from typing import Any, Protocol, cast
from typing_extensions import TypedDict

from backend.config import get_settings

logger = logging.getLogger(__name__)


Document = Mapping[str, object]
ASCENDING: int = 1


class DatabaseStatus(TypedDict):
    connected: bool
    backend: str
    database: str
    fallback_active: bool
    last_error: str | None


class DatabaseAdmin(Protocol):
    def command(self, command: str) -> object: ...


class DatabaseCursor(Protocol):
    def sort(
        self,
        key_or_list: str | Sequence[tuple[str, int]],
        direction: int | None = None,
    ) -> Iterable[Document]: ...

    def __iter__(self) -> Iterator[Document]: ...


class DatabaseCollection(Protocol):
    def find(
        self,
        filter: Mapping[str, object] | None = None,
        projection: Mapping[str, int] | None = None,
    ) -> DatabaseCursor: ...

    def find_one(
        self,
        filter: Mapping[str, object],
        projection: Mapping[str, int] | None = None,
    ) -> Document | None: ...

    def insert_one(self, document: Mapping[str, object]) -> object: ...

    def insert_many(self, documents: Iterable[Mapping[str, object]]) -> object: ...

    def delete_many(self, filter: Mapping[str, object]) -> object: ...

    def update_one(
        self,
        filter: Mapping[str, object],
        update: Mapping[str, object],
        upsert: bool = False,
    ) -> object: ...

    def count_documents(self, filter: Mapping[str, object]) -> int: ...

    def create_index(
        self,
        keys: Sequence[tuple[str, int]],
        unique: bool = False,
    ) -> object: ...


class DatabaseHandle(Protocol):
    def __getitem__(self, name: str) -> DatabaseCollection: ...


class DatabaseClient(Protocol):
    admin: DatabaseAdmin

    def __getitem__(self, name: str) -> DatabaseHandle: ...

    def close(self) -> None: ...


class MongoClientConstructor(Protocol):
    def __call__(self, host: str, /, *args: Any, **kwargs: Any) -> DatabaseClient: ...


class MockMongoClientConstructor(Protocol):
    def __call__(self, *args: Any, **kwargs: Any) -> DatabaseClient: ...


def load_mongo_client_constructor() -> MongoClientConstructor | None:
    try:
        pymongo_module = import_module("pymongo")
    except ImportError:  # pragma: no cover - optional dependency at runtime
        return None

    mongo_client = getattr(pymongo_module, "MongoClient", None)
    if mongo_client is None or not callable(mongo_client):
        return None

    return cast(MongoClientConstructor, mongo_client)


def load_mongomock_client_constructor() -> MockMongoClientConstructor | None:
    try:
        mongomock_module = import_module("mongomock")
    except ImportError:  # pragma: no cover - optional dependency at runtime
        return None

    mongo_client = getattr(mongomock_module, "MongoClient", None)
    if mongo_client is None or not callable(mongo_client):
        return None

    return cast(MockMongoClientConstructor, mongo_client)


class MongoDatabase:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.client: DatabaseClient | None = None
        self.db: DatabaseHandle | None = None
        self._mongo_client = load_mongo_client_constructor()
        self._mock_mongo_client = load_mongomock_client_constructor()
        self.backend_name = "disconnected"
        self.last_error: str | None = None

    def connect(self) -> None:
        if self.client is not None and self.db is not None:
            return

        if self.settings.use_mock_db:
            self._connect_mock(reason="USE_MOCK_DB is enabled.")
        else:
            if self._mongo_client is None:
                self.last_error = "PyMongo is not installed."
                if not self.settings.allow_mock_db_fallback:
                    raise RuntimeError("pymongo is required for live database mode.")
                self._connect_mock(reason="PyMongo is unavailable, so the app fell back to mongomock.")
            else:
                try:
                    client = self._mongo_client(self.settings.mongo_url, serverSelectionTimeoutMS=5000)
                    client.admin.command("ping")
                    self.client = client
                    self.backend_name = "mongodb"
                    self.last_error = None
                except Exception as exc:
                    self.client = None
                    self.last_error = "Could not connect to MongoDB at the configured MONGO_URL."

                    if not self.settings.allow_mock_db_fallback:
                        raise

                    self._connect_mock(reason="MongoDB was unavailable, so the app fell back to mongomock.")
                    logger.warning("MongoDB connection failed, using mongomock fallback: %s", exc)

        client = self.client
        if client is None:
            raise RuntimeError("Database client initialization failed.")

        self.db = client[self.settings.mongo_db_name]
        self._ensure_indexes()

    def _connect_mock(self, reason: str) -> None:
        if self._mock_mongo_client is None:
            raise RuntimeError("mongomock is required for mock database mode.")

        self.client = self._mock_mongo_client()
        self.backend_name = "mongomock"
        if self.last_error is None:
            self.last_error = reason

    def _ensure_indexes(self) -> None:
        self.collection("customers").create_index([("id", ASCENDING)], unique=True)
        self.collection("customers").create_index([("email", ASCENDING)], unique=True)
        self.collection("orders").create_index([("id", ASCENDING)], unique=True)
        self.collection("orders").create_index([("customer_id", ASCENDING)])
        self.collection("products").create_index([("id", ASCENDING)], unique=True)
        self.collection("products").create_index([("sku", ASCENDING)], unique=True)
        self.collection("product_embeddings").create_index([("product_id", ASCENDING)], unique=True)

    def collection(self, name: str) -> DatabaseCollection:
        if self.db is None:
            self.connect()
        db = self.db
        if db is None:
            raise RuntimeError("Database connection is not available.")
        return db[name]

    def clear_collection(self, name: str) -> None:
        self.collection(name).delete_many({})

    def close(self) -> None:
        client = self.client
        if client is not None:
            client.close()
        self.client = None
        self.db = None
        self.backend_name = "disconnected"

    def status(self) -> DatabaseStatus:
        connected = self.client is not None and self.db is not None
        return {
            "connected": connected,
            "backend": self.backend_name,
            "database": self.settings.mongo_db_name,
            "fallback_active": self.backend_name == "mongomock",
            "last_error": self.last_error,
        }


_database = MongoDatabase()


def get_database() -> MongoDatabase:
    _database.connect()
    return _database

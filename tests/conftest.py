import os
from collections.abc import Generator

os.environ.setdefault("USE_MOCK_DB", "true")
os.environ.setdefault("ALLOW_MOCK_DB_FALLBACK", "true")
os.environ.setdefault("DEMO_MODE", "true")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ["GROQ_API_KEY"] = ""
os.environ.setdefault("LOG_LEVEL", "ERROR")

import pytest

from backend.services.crm_service import crm_service
from backend.services.pim_service import pim_service
from database.db import get_database


@pytest.fixture(autouse=True)
def reset_demo_data() -> Generator[None, None, None]:
    database = get_database()

    for collection_name in ["customers", "orders", "products", "product_embeddings"]:
        database.clear_collection(collection_name)

    crm_service.seed_demo_data()
    pim_service.seed_demo_products()
    yield

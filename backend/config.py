from functools import lru_cache
import importlib
import importlib.util
from typing import Any, Type

from pydantic import Field

# Resolve `BaseSettings` dynamically so editors won't show import errors
# when the current interpreter doesn't have `pydantic-settings` installed.
BaseSettings: Type[Any]
_ps_spec = importlib.util.find_spec("pydantic_settings")
if _ps_spec is not None:
    _ps_mod = importlib.import_module("pydantic_settings")
    BaseSettings = getattr(_ps_mod, "BaseSettings")
else:
    _pyd_spec = importlib.util.find_spec("pydantic")
    if _pyd_spec is not None:
        _pyd_mod = importlib.import_module("pydantic")
        # Use pydantic's BaseSettings when available as a fallback.
        BaseSettings = getattr(_pyd_mod, "BaseSettings", object)
    else:
        class _BaseSettingsStub:
            pass
        BaseSettings = _BaseSettingsStub


class Settings(BaseSettings):
    app_name: str = "AI-Powered CRM + PIM with Assistant, Agent, Search & Decision Engine"
    app_version: str = "1.0.0"
    environment: str = "development"
    api_prefix: str = "/api"
    mongo_url: str = "mongodb://localhost:27017"
    mongo_db_name: str = "ai_crm_pim"
    use_mock_db: bool = False
    allow_mock_db_fallback: bool = True
    groq_api_key: str = ""
    groq_model: str = "llama-3.1-8b-instant"
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    frontend_origin: str = "http://localhost:5173"
    woocommerce_base_url: str = ""
    woocommerce_consumer_key: str = ""
    woocommerce_consumer_secret: str = ""
    demo_mode: bool = True
    default_search_limit: int = Field(default=5, ge=1, le=20)
    request_timeout_seconds: float = Field(default=20.0, ge=1.0, le=120.0)
    log_level: str = "INFO"

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


@lru_cache
def get_settings() -> Settings:
    return Settings()

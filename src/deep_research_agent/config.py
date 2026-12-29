"""Settings and models, read from .env."""

import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.exceptions import OutputParserException

load_dotenv()

REQUIRED = ("ANTHROPIC_API_KEY", "TAVILY_API_KEY", "LLM_MODEL", "FAST_MODEL")


def missing_settings() -> str:
    """A message naming the settings that are not filled in, or "" if all are."""
    missing = [name for name in REQUIRED if not os.environ.get(name)]
    return f"Missing in .env: {', '.join(missing)}. Copy .env.example to .env and fill it in." if missing else ""


def fast_model():
    """The cheap model, for planning, extraction and checks."""
    return init_chat_model(os.environ["FAST_MODEL"], max_tokens=16000)


def strong_model():
    """The best model, for writing the final report."""
    return init_chat_model(os.environ["LLM_MODEL"], max_tokens=16000)


def structured(schema):
    """The cheap model, replying in the shape of schema. Retries if a reply breaks its limits."""
    return (
        fast_model()
        .with_structured_output(schema, method="json_schema")
        .with_retry(retry_if_exception_type=(OutputParserException,), stop_after_attempt=3)
    )

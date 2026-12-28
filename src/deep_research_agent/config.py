"""Settings and models, read from .env."""

import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.exceptions import OutputParserException

load_dotenv()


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

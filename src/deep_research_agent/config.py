"""Settings and models, read from .env."""

import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model

load_dotenv()


def fast_model():
    """The cheap model, for planning, extraction and checks."""
    return init_chat_model(os.environ["FAST_MODEL"], max_tokens=16000)

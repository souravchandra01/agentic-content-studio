"""
LLM client factory
"""

from langchain_groq import ChatGroq
from config.constants import GROQ_MODEL_NAME, DEFAULT_TEMPERATURE, DEFAULT_MAX_TOKENS


def get_model(temperature=DEFAULT_TEMPERATURE, max_tokens=DEFAULT_MAX_TOKENS):
    return ChatGroq(
        model=GROQ_MODEL_NAME,
        streaming=False,
        temperature=temperature,
        max_tokens=max_tokens
    )
"""Configurable LLM access (OpenRouter by default). See factory.get_llm()."""
from app.ai.llm.base import LLMClient, LLMError, LLMResult
from app.ai.llm.factory import describe, get_llm

__all__ = ["LLMClient", "LLMError", "LLMResult", "describe", "get_llm"]
